"""
Train a scikit-learn intent classifier (TfidfVectorizer + LogisticRegression) and save as joblib.
Run from repo root: python scripts/train_intent_model.py
Output: models/intent_clf.joblib (set INTENT_MODEL_PATH or use default).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Example training phrases per intent (expand with your own data or load from DB/CSV)
TRAINING_DATA: list[tuple[str, str]] = [
    # check_balance
    ("What is my balance?", "check_balance"),
    ("Show my account balance", "check_balance"),
    ("How much do I have?", "check_balance"),
    ("Check my balance", "check_balance"),
    ("What's my checking balance?", "check_balance"),
    ("Balance in my account", "check_balance"),
    ("I want to see my balance", "check_balance"),
    # transfer_money
    ("Transfer 100 dollars to John", "transfer_money"),
    ("Send money to my sister", "transfer_money"),
    ("I need to transfer funds", "transfer_money"),
    ("Pay 50 to Alex", "transfer_money"),
    ("Transfer to account 12345", "transfer_money"),
    ("Send 200 to mom", "transfer_money"),
    ("I want to transfer money", "transfer_money"),
    # pay_bill
    ("Pay my electricity bill", "pay_bill"),
    ("I need to pay a bill", "pay_bill"),
    ("Pay bill for water", "pay_bill"),
    ("Pay my credit card bill", "pay_bill"),
    ("I want to pay the gas bill", "pay_bill"),
    # view_transactions
    ("Show my recent transactions", "view_transactions"),
    ("View transaction history", "view_transactions"),
    ("I want to see my transactions", "view_transactions"),
    ("Last 10 transactions", "view_transactions"),
    ("Show my statement", "view_transactions"),
    ("See my account history", "view_transactions"),
    # block_card
    ("Block my card", "block_card"),
    ("My card is lost", "block_card"),
    ("Disable my debit card", "block_card"),
    ("I need to block my card", "block_card"),
    ("Cancel my card", "block_card"),
    ("Card has been stolen", "block_card"),
    # greeting
    ("Hello", "greeting"),
    ("Hi there", "greeting"),
    ("Hey", "greeting"),
    ("Good morning", "greeting"),
    # goodbye
    ("Thanks bye", "goodbye"),
    ("Thank you", "goodbye"),
    ("Goodbye", "goodbye"),
    ("Bye", "goodbye"),
]

# Add variations and duplicates to improve robustness (optional)
EXTRA = [
    ("What's my balance", "check_balance"),
    ("Transfer money", "transfer_money"),
    ("Pay bill", "pay_bill"),
    ("View transactions", "view_transactions"),
    ("Block card", "block_card"),
]
TRAINING_DATA = TRAINING_DATA + EXTRA


def main():
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline
        import joblib
    except ImportError as e:
        print("Install scikit-learn: pip install scikit-learn")
        raise SystemExit(1) from e

    from config import settings

    X = [text for text, _ in TRAINING_DATA]
    y = [label for _, label in TRAINING_DATA]

    vectorizer = TfidfVectorizer(
        max_features=5000,
        ngram_range=(1, 2),
        min_df=1,
        stop_words="english",
        lowercase=True,
    )
    clf = LogisticRegression(max_iter=500, random_state=42, class_weight="balanced")
    pipeline = Pipeline([("tfidf", vectorizer), ("clf", clf)])
    pipeline.fit(X, y)

    out_path = Path(settings.intent_model_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, out_path)
    print(f"Saved intent model to {out_path}")
    print(f"Classes: {list(pipeline.classes_)}")


if __name__ == "__main__":
    main()
