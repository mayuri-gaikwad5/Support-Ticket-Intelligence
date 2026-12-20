-- Keep the latest client-accepted verified resolution active while preserving history.
-- Run after 003_user_resolution_workflow.sql.

ALTER TABLE ticket_resolutions
    ADD COLUMN IF NOT EXISTS is_current BOOLEAN NOT NULL DEFAULT FALSE;

UPDATE ticket_resolutions
SET is_current = TRUE
WHERE status = 'verified'
  AND NOT EXISTS (
      SELECT 1
      FROM ticket_resolutions newer
      WHERE newer.ticket_id = ticket_resolutions.ticket_id
        AND newer.status = 'verified'
        AND newer.verified_at > ticket_resolutions.verified_at
  );

DROP INDEX IF EXISTS idx_one_verified_resolution_per_ticket;

CREATE UNIQUE INDEX IF NOT EXISTS idx_one_current_verified_resolution_per_ticket
    ON ticket_resolutions(ticket_id)
    WHERE is_current = TRUE;

ALTER TABLE ticket_resolutions
    DROP CONSTRAINT IF EXISTS ticket_resolutions_current_must_be_verified;

ALTER TABLE ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_current_must_be_verified
    CHECK (is_current = FALSE OR status = 'verified');
