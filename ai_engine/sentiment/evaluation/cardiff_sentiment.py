from transformers import pipeline

MODEL_NAME = "cardiffnlp/twitter-roberta-base-sentiment-latest"

_classifier = None


def _load_classifier():
    global _classifier

    if _classifier is None:
        _classifier = pipeline(
            task="text-classification",
            model=MODEL_NAME,
            tokenizer=MODEL_NAME,
            device=-1,
        )

    return _classifier


def analyze_sentiment(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text cannot be empty.")

    classifier = _load_classifier()

    result = classifier(
        text.strip(),
        truncation=True,
        max_length=512,
    )[0]

    return {
        "sentiment": result["label"].capitalize(),
        "score": round(float(result["score"]), 4),
        "model": MODEL_NAME,
    }
