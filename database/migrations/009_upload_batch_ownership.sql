-- SupportIQ: record the user who initiated each bulk upload.
-- Existing rows remain NULL and retain legacy ticket-assignment access.
-- This migration does not alter submitted_tickets or knowledge_base.

BEGIN;

ALTER TABLE public.upload_batches
    ADD COLUMN IF NOT EXISTS uploaded_by BIGINT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.upload_batches'::regclass
          AND conname = 'upload_batches_uploaded_by_fkey'
    ) THEN
        ALTER TABLE public.upload_batches
            ADD CONSTRAINT upload_batches_uploaded_by_fkey
            FOREIGN KEY (uploaded_by)
            REFERENCES public.users(id)
            ON DELETE SET NULL;
    END IF;
END;
$$;

CREATE INDEX IF NOT EXISTS idx_upload_batches_uploaded_by
    ON public.upload_batches(uploaded_by);

COMMIT;
