-- Keep the latest verified resolution active while preserving all prior attempts.
-- Run after 003_user_resolution_workflow.sql.
-- The initial backfill runs only when is_current is first introduced. Re-running
-- this migration must not reactivate a resolution that a client later rejected.

BEGIN;

DO $$
DECLARE
    current_column_exists BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'ticket_resolutions'
          AND column_name = 'is_current'
    ) INTO current_column_exists;

    IF NOT current_column_exists THEN
        ALTER TABLE ticket_resolutions
            ADD COLUMN is_current BOOLEAN NOT NULL DEFAULT FALSE;

        WITH ranked_verified AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY ticket_id
                       ORDER BY verified_at DESC NULLS LAST, id DESC
                   ) AS position
            FROM ticket_resolutions
            WHERE resolution_status = 'verified'
        )
        UPDATE ticket_resolutions AS resolution
        SET is_current = (ranked_verified.position = 1)
        FROM ranked_verified
        WHERE resolution.id = ranked_verified.id;
    END IF;
END
$$;

DROP INDEX IF EXISTS idx_one_verified_resolution_per_ticket;

CREATE UNIQUE INDEX IF NOT EXISTS idx_one_current_verified_resolution_per_ticket
    ON ticket_resolutions(ticket_id)
    WHERE is_current = TRUE;

ALTER TABLE ticket_resolutions
    DROP CONSTRAINT IF EXISTS ticket_resolutions_current_must_be_verified;

ALTER TABLE ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_current_must_be_verified
    CHECK (is_current = FALSE OR resolution_status = 'verified');

COMMIT;
