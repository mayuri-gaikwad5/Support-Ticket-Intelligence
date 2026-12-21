-- SupportIQ: separate historical recommendation decisions from approved ticket-resolution retrieval.
-- Existing knowledge_base and resolved_ticket_knowledge records are preserved.
-- Apply after migration 006.

BEGIN;

CREATE TABLE IF NOT EXISTS ticket_resolution_feedback (
    id BIGSERIAL PRIMARY KEY,
    ticket_id VARCHAR(100) NOT NULL REFERENCES submitted_tickets(ticket_id) ON DELETE CASCADE,
    source_issue_id VARCHAR(100) NOT NULL,
    source_ticket_id VARCHAR(100) REFERENCES submitted_tickets(ticket_id) ON DELETE RESTRICT,
    source_resolution_id BIGINT REFERENCES ticket_resolutions(id) ON DELETE RESTRICT,
    decision VARCHAR(10) NOT NULL CHECK (decision IN ('accepted', 'declined')),
    CHECK ((source_ticket_id IS NULL) = (source_resolution_id IS NULL)),
    decision_reason TEXT,
    acted_by BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (ticket_id, source_issue_id)
);

CREATE INDEX IF NOT EXISTS idx_ticket_resolution_feedback_ticket
    ON ticket_resolution_feedback(ticket_id);
CREATE INDEX IF NOT EXISTS idx_ticket_resolution_feedback_source
    ON ticket_resolution_feedback(source_ticket_id);

CREATE TABLE IF NOT EXISTS approved_ticket_resolutions (
    id BIGSERIAL PRIMARY KEY,
    resolution_id BIGINT NOT NULL UNIQUE REFERENCES ticket_resolutions(id) ON DELETE RESTRICT,
    source_ticket_id VARCHAR(100) NOT NULL REFERENCES submitted_tickets(ticket_id) ON DELETE RESTRICT,
    searchable_text TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    approved_by BIGINT NOT NULL REFERENCES users(id),
    approved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_approved_ticket_resolutions_source_ticket
    ON approved_ticket_resolutions(source_ticket_id);

-- Do not silently omit legacy approved resolutions that have no embedding.
-- Stop before creating the new corpus so the operator can investigate the records.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM resolved_ticket_knowledge
        WHERE approval_status = 'approved'
          AND embedding IS NULL
    ) THEN
        RAISE EXCEPTION
            'Migration stopped: approved legacy resolution candidates contain NULL embeddings. Resolve these records before applying migration 007.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM resolved_ticket_knowledge
        WHERE approval_status = 'approved'
          AND reviewed_by IS NULL
    ) THEN
        RAISE EXCEPTION
            'Migration stopped: approved legacy resolution candidates contain no Supervisor reviewer. Repair the review audit data before applying migration 007.';
    END IF;
END
$$;

-- Keep the legacy review queue intact, but backfill the new retrieval corpus
-- only from records that were already Supervisor-approved.
INSERT INTO approved_ticket_resolutions (
    resolution_id, source_ticket_id, searchable_text, embedding, approved_by, approved_at
)
SELECT legacy.resolution_id, resolution.ticket_id, legacy.searchable_text,
       legacy.embedding, legacy.reviewed_by, COALESCE(legacy.reviewed_at, CURRENT_TIMESTAMP)
FROM resolved_ticket_knowledge AS legacy
JOIN ticket_resolutions AS resolution ON resolution.id = legacy.resolution_id
WHERE legacy.approval_status = 'approved'
  AND legacy.embedding IS NOT NULL
  AND legacy.reviewed_by IS NOT NULL
ON CONFLICT (resolution_id) DO NOTHING;

-- Old workflow marked resolutions verified before Supervisor approval.
-- Revert only legacy candidates that were never approved; preserve approved history.
UPDATE ticket_resolutions AS resolution
SET resolution_status = CASE
        WHEN legacy.approval_status = 'rejected' THEN 'unsuccessful'
        ELSE 'attempted'
    END,
    verified_by = NULL,
    verified_at = NULL,
    is_current = FALSE
FROM resolved_ticket_knowledge AS legacy
WHERE legacy.resolution_id = resolution.id
  AND legacy.approval_status <> 'approved';

-- Return tickets whose only candidate was pending/rejected to In Progress.
UPDATE submitted_tickets AS ticket
SET ticket_status = 'In Progress',
    updated_at = CURRENT_TIMESTAMP
WHERE ticket.ticket_status = 'Resolved'
  AND EXISTS (
      SELECT 1
      FROM ticket_resolutions resolution
      JOIN resolved_ticket_knowledge legacy ON legacy.resolution_id = resolution.id
      WHERE resolution.ticket_id = ticket.ticket_id
        AND legacy.approval_status <> 'approved'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM ticket_resolutions approved_resolution
      JOIN resolved_ticket_knowledge approved_legacy
          ON approved_legacy.resolution_id = approved_resolution.id
      WHERE approved_resolution.ticket_id = ticket.ticket_id
        AND approved_legacy.approval_status = 'approved'
  );

COMMIT;
