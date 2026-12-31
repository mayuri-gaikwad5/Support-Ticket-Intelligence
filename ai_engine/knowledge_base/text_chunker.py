"""Tokenizer-aware overlapping text chunking for embedding retrieval."""


DEFAULT_CHUNK_SIZE = 180
DEFAULT_CHUNK_OVERLAP = 30


def split_text_into_chunks(
    text,
    tokenizer,
    chunk_size=DEFAULT_CHUNK_SIZE,
    overlap=DEFAULT_CHUNK_OVERLAP,
):
    """Split text by model tokens, preserving overlap between adjacent chunks.

    Text within the model limit is returned unchanged (apart from trimming).
    Special tokens are excluded while counting so the model can add its own
    special tokens when encoding each chunk.
    """
    if text is None or not str(text).strip():
        raise ValueError("Text cannot be empty.")

    if not isinstance(chunk_size, int) or chunk_size < 1:
        raise ValueError("chunk_size must be a positive integer.")

    if not isinstance(overlap, int) or not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be between zero and chunk_size - 1.")

    normalized_text = str(text).strip()
    if tokenizer is None:
        return [normalized_text]

    token_ids = tokenizer.encode(
        normalized_text,
        add_special_tokens=False,
    )
    if len(token_ids) <= chunk_size:
        return [normalized_text]

    step = chunk_size - overlap
    chunks = []

    for start in range(0, len(token_ids), step):
        token_window = token_ids[start:start + chunk_size]
        if not token_window:
            break

        chunk = tokenizer.decode(
            token_window,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=True,
        ).strip()
        if chunk:
            chunks.append(chunk)

        if start + chunk_size >= len(token_ids):
            break

    return chunks
