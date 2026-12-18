CREATE TABLE IF NOT EXISTS recommendation_feedback (
    id BIGSERIAL PRIMARY KEY,
    issue_id VARCHAR(20) NOT NULL,
    ticket_description TEXT NOT NULL,
    decision VARCHAR(10) NOT NULL
        CHECK (decision IN ('accepted', 'rejected')),
    similarity_score DOUBLE PRECISION NOT NULL
        CHECK (similarity_score >= 0 AND similarity_score <= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_recommendation_feedback_issue_id
ON recommendation_feedback(issue_id);

CREATE INDEX IF NOT EXISTS idx_recommendation_feedback_created_at
ON recommendation_feedback(created_at);