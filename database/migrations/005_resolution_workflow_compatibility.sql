-- Idempotent compatibility updates for databases where migration 003
-- was applied before its final review/client-feedback columns were added.
-- Run after 003_user_resolution_workflow.sql and 004_current_verified_resolution.sql.

ALTER TABLE resolved_ticket_knowledge
    ADD COLUMN IF NOT EXISTS review_notes TEXT;

ALTER TABLE submitted_tickets
    ADD COLUMN IF NOT EXISTS client_resolution_confirmed BOOLEAN,
    ADD COLUMN IF NOT EXISTS client_resolution_feedback TEXT,
    ADD COLUMN IF NOT EXISTS client_confirmed_at TIMESTAMPTZ;

ALTER TABLE recommendation_feedback
    ADD COLUMN IF NOT EXISTS ticket_id VARCHAR(100) REFERENCES submitted_tickets(ticket_id),
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT,
    ADD COLUMN IF NOT EXISTS acted_by BIGINT REFERENCES users(id);
