
import pandas as pd

from ai_engine.sentiment.sentiment_analyzer import analyze_sentiment


DATASET_PATH = "data/processed/english_keep_final.csv"

test_samples = [
    {"id": "8423", "expected": "Neutral"},
    {"id": "6245", "expected": "Neutral"},
    {"id": "6511", "expected": "Neutral"},
    {"id": "8158", "expected": "Neutral"},
    {"id": "5010", "expected": "Neutral"},
    {"id": "16", "expected": "Neutral"},
]


df = pd.read_csv(DATASET_PATH)

correct = 0

for sample in test_samples:
    row = df[
        df["ticket_ids"].astype(str).str.contains(
            rf"\[{sample['id']}\]", regex=True
        )
    ]

    if row.empty:
        print(f"Ticket {sample['id']} not found.")
        continue

    text = row.iloc[0]["text"]
    result = analyze_sentiment(text)

    predicted = result["sentiment"]
    expected = sample["expected"]
    passed = predicted == expected

    correct += int(passed)

    print(f"\nTicket ID: {sample['id']}")
    print(f"Expected: {expected}")
    print(f"Predicted: {predicted}")
    print(f"Score: {result['score']}")
    print(f"Result: {'PASS' if passed else 'MISMATCH'}")
    print("-" * 60)

print(f"\nCorrect: {correct}/{len(test_samples)}")
