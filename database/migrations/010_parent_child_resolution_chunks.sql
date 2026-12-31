-- Parent-child chunk storage for Supervisor-approved historical resolutions.
-- Apply after migration 009. Existing approved records are preserved and
-- backfilled as one child chunk using their existing embedding.

BEGIN;

CREATE TABLE IF NOT EXISTS approved_ticket_resolution_chunks (
    id BIGSERIAL PRIMARY KEY,
    approved_resolution_id BIGINT NOT NULL
        REFERENCES approved_ticket_resolutions(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    chunk_text TEXT NOT NULL CHECK (btrim(chunk_text) <> ''),
    embedding VECTOR(384) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_approved_resolution_chunk_order
        UNIQUE (approved_resolution_id, chunk_index)
);

-- Dense nearest-neighbour search operates at child-chunk level.
CREATE INDEX IF NOT EXISTS idx_approved_resolution_chunks_embedding
    ON approved_ticket_resolution_chunks
    USING hnsw (embedding vector_cosine_ops);

-- Parent grouping and reconstruction in original document order.
CREATE INDEX IF NOT EXISTS idx_approved_resolution_chunks_parent_order
    ON approved_ticket_resolution_chunks (approved_resolution_id, chunk_index);

-- Preserve all existing approved knowledge as one initial child chunk.
INSERT INTO approved_ticket_resolution_chunks (
    approved_resolution_id, chunk_index, chunk_text, embedding
)
SELECT id, 0, searchable_text, embedding
FROM approved_ticket_resolutions
ON CONFLICT (approved_resolution_id, chunk_index) DO NOTHING;

COMMIT;
