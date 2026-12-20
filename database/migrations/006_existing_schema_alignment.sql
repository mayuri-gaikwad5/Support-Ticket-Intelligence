
-- SupportIQ: align the partially migrated resolution workflow schema.
-- Run only after reviewing and approving this migration.
-- Preserves existing foreign-key deletion behavior.

BEGIN;

-- 1. Refuse to proceed if existing resolution records have no root cause.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM public.ticket_resolutions
        WHERE root_cause IS NULL
    ) THEN
        RAISE EXCEPTION
            'Migration stopped: ticket_resolutions contains NULL root_cause values.';
    END IF;
END
$$;

-- 2. Enforce the intended root_cause requirement.
ALTER TABLE public.ticket_resolutions
    ALTER COLUMN root_cause SET NOT NULL;

-- 3. Add is_current and backfill only when the column is new.
DO $$
DECLARE
    current_column_exists BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'ticket_resolutions'
          AND column_name = 'is_current'
    )
    INTO current_column_exists;

    IF NOT current_column_exists THEN
        ALTER TABLE public.ticket_resolutions
            ADD COLUMN is_current BOOLEAN NOT NULL DEFAULT FALSE;

        WITH ranked_verified AS (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY ticket_id
                    ORDER BY verified_at DESC NULLS LAST, id DESC
                ) AS position
            FROM public.ticket_resolutions
            WHERE resolution_status = 'verified'
        )
        UPDATE public.ticket_resolutions AS resolution
        SET is_current = (ranked_verified.position = 1)
        FROM ranked_verified
        WHERE resolution.id = ranked_verified.id;
    END IF;
END
$$;

-- 4. Replace the historical unique index.
DROP INDEX IF EXISTS public.idx_one_verified_resolution_per_ticket;

CREATE UNIQUE INDEX IF NOT EXISTS
    idx_one_current_verified_resolution_per_ticket
ON public.ticket_resolutions(ticket_id)
WHERE is_current = TRUE;

-- 5. Ensure only verified resolutions can be current.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.ticket_resolutions'::regclass
          AND conname = 'ticket_resolutions_current_must_be_verified'
    ) THEN
        ALTER TABLE public.ticket_resolutions
            ADD CONSTRAINT ticket_resolutions_current_must_be_verified
            CHECK (
                is_current = FALSE
                OR resolution_status = 'verified'
            );
    END IF;
END
$$;

-- 6. Add missing knowledge-review notes.
ALTER TABLE public.resolved_ticket_knowledge
    ADD COLUMN IF NOT EXISTS review_notes TEXT;

-- 7. Add missing client feedback fields.
ALTER TABLE public.submitted_tickets
    ADD COLUMN IF NOT EXISTS client_resolution_confirmed BOOLEAN,
    ADD COLUMN IF NOT EXISTS client_resolution_feedback TEXT,
    ADD COLUMN IF NOT EXISTS client_confirmed_at TIMESTAMPTZ;

-- Existing foreign keys are intentionally preserved.
-- recommendation_feedback is intentionally untouched.
-- knowledge_base is intentionally untouched.

COMMIT;
