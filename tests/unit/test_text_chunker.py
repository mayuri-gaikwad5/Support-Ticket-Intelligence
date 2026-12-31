import pytest

from ai_engine.knowledge_base.text_chunker import split_text_into_chunks


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        return [int(token) for token in text.split()]

    def decode(
        self,
        token_ids,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=True,
    ):
        return " ".join(str(token) for token in token_ids)


def test_short_text_is_returned_as_one_unchanged_chunk():
    text = "1 2 3 4"

    assert split_text_into_chunks(text, FakeTokenizer()) == [text]


def test_long_text_uses_180_tokens_with_30_token_overlap():
    text = " ".join(str(token) for token in range(400))

    chunks = split_text_into_chunks(text, FakeTokenizer())

    token_chunks = [[int(token) for token in chunk.split()] for chunk in chunks]
    assert [len(chunk) for chunk in token_chunks] == [180, 180, 100]
    assert token_chunks[0][-30:] == token_chunks[1][:30]
    assert token_chunks[1][-30:] == token_chunks[2][:30]
    assert token_chunks[0][0] == 0
    assert token_chunks[-1][-1] == 399


def test_custom_chunk_settings_are_respected():
    chunks = split_text_into_chunks(
        " ".join(str(token) for token in range(12)),
        FakeTokenizer(),
        chunk_size=6,
        overlap=2,
    )

    assert [len(chunk.split()) for chunk in chunks] == [6, 6, 4]
    assert chunks[0].split()[-2:] == chunks[1].split()[:2]


@pytest.mark.parametrize(
    "text,chunk_size,overlap",
    [
        ("", 180, 30),
        ("text", 0, 0),
        ("text", 10, 10),
        ("text", 10, -1),
    ],
)
def test_rejects_invalid_chunk_inputs(text, chunk_size, overlap):
    with pytest.raises(ValueError):
        split_text_into_chunks(
            text,
            FakeTokenizer(),
            chunk_size=chunk_size,
            overlap=overlap,
        )
