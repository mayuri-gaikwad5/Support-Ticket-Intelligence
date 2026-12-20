-- SupportIQ authentication, assignment, resolution history and knowledge review.
-- Safe to run repeatedly. Run 004 immediately after this migration.

BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('supervisor', 'support_team', 'client')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE submitted_tickets
    ADD COLUMN IF NOT EXISTS client_id BIGINT REFERENCES users(id),
    ADD COLUMN IF NOT EXISTS assigned_to BIGINT REFERENCES users(id);

CREATE INDEX IF NOT EXISTS idx_submitted_tickets_client_id
    ON submitted_tickets(client_id);
CREATE INDEX IF NOT EXISTS idx_submitted_tickets_assigned_to
    ON submitted_tickets(assigned_to);

CREATE TABLE IF NOT EXISTS ticket_resolutions (
    id BIGSERIAL PRIMARY KEY,
    ticket_id VARCHAR(100) NOT NULL REFERENCES submitted_tickets(ticket_id) ON DELETE CASCADE,
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    root_cause TEXT NOT NULL,
    resolution_steps TEXT NOT NULL,
    verification_notes TEXT,
    resolution_status VARCHAR(20) NOT NULL DEFAULT 'attempted'
        CHECK (resolution_status IN ('attempted', 'unsuccessful', 'verified')),
    created_by BIGINT NOT NULL REFERENCES users(id),
    verified_by BIGINT REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_at TIMESTAMPTZ,
    UNIQUE(ticket_id, attempt_number),
    CHECK (
        (resolution_status = 'verified' AND verified_by IS NOT NULL AND verified_at IS NOT NULL)
        OR resolution_status <> 'verified'
    )
);

-- Migration 004 replaces this historical constraint with the is_current index.
-- Do not recreate the old index if 004 has already been applied.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'ticket_resolutions'
          AND column_name = 'is_current'
    ) THEN
        CREATE UNIQUE INDEX IF NOT EXISTS idx_one_verified_resolution_per_ticket
            ON ticket_resolutions(ticket_id)
            WHERE resolution_status = 'verified';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS resolved_ticket_knowledge (
    id BIGSERIAL PRIMARY KEY,
    resolution_id BIGINT NOT NULL UNIQUE REFERENCES ticket_resolutions(id) ON DELETE CASCADE,
    searchable_text TEXT NOT NULL,
    embedding VECTOR(384),
    approval_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    reviewed_by BIGINT REFERENCES users(id),
    reviewed_at TIMESTAMPTZ,
    review_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (approval_status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL)
        OR (approval_status <> 'pending' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);

ALTER TABLE recommendation_feedback
    ADD COLUMN IF NOT EXISTS ticket_id VARCHAR(100) REFERENCES submitted_tickets(ticket_id),
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT,
    ADD COLUMN IF NOT EXISTS acted_by BIGINT REFERENCES users(id);

-- Client feedback is separate from operator verification.
ALTER TABLE submitted_tickets
    ADD COLUMN IF NOT EXISTS client_resolution_confirmed BOOLEAN,
    ADD COLUMN IF NOT EXISTS client_resolution_feedback TEXT,
    ADD COLUMN IF NOT EXISTS client_confirmed_at TIMESTAMPTZ;

ALTER TABLE resolved_ticket_knowledge ADD COLUMN IF NOT EXISTS review_notes TEXT;

COMMIT;
