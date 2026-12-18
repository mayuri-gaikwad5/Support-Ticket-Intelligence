
CREATE TABLE IF NOT EXISTS classification_confirmations (
    id BIGSERIAL PRIMARY KEY,

    ticket_description TEXT NOT NULL,

    bart_primary_category VARCHAR(100),
    gemini_primary_category VARCHAR(100),
    gemini_secondary_categories JSONB NOT NULL DEFAULT '[]'::jsonb,
    identified_issues JSONB NOT NULL DEFAULT '[]'::jsonb,

    confirmed_primary_category VARCHAR(100) NOT NULL,
    confirmed_secondary_categories JSONB NOT NULL DEFAULT '[]'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_classification_confirmations_created_at
ON classification_confirmations(created_at);
