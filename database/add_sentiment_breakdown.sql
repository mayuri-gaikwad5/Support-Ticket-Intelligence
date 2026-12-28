-- Additive migration: retain the legacy sentiment value and persist distinct
-- clause-level labels for a more informative display.
ALTER TABLE submitted_tickets
ADD COLUMN IF NOT EXISTS sentiment_breakdown JSONB NOT NULL DEFAULT '[]'::jsonb;
