"""Intent Classification: spaCy textcat or separate ML model."""

from app.intent.classifier import IntentClassifier, get_intent_classifier

__all__ = ["IntentClassifier", "get_intent_classifier"]
