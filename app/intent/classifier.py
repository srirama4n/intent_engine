"""Intent classification: rules from config + optional ML model (scikit-learn pipeline)."""
import re
import time
from pathlib import Path

from app.core.logging import get_logger
from app.core.dialogue_config import get_intent_rules
from config import settings

logger = get_logger(__name__)

# Cache compiled rules for 60s to avoid recompiling on every request
_compiled_rules: list[tuple[re.Pattern, str]] | None = None
_compiled_rules_at: float = 0
_COMPILED_RULES_TTL = 60


def _get_compiled_rules() -> list[tuple[re.Pattern, str]]:
    """Load intent rules from config, compile regex, cache for TTL."""
    global _compiled_rules, _compiled_rules_at
    now = time.monotonic()
    if _compiled_rules is not None and (now - _compiled_rules_at) < _COMPILED_RULES_TTL:
        return _compiled_rules
    rules = get_intent_rules()
    compiled = []
    for r in rules:
        try:
            pattern = re.compile(r["pattern"], re.IGNORECASE)
            compiled.append((pattern, r["intent"]))
        except re.error as e:
            logger.warning("intent_rule_compile_skipped", pattern_preview=str(r.get("pattern", ""))[:50], error=str(e))
    _compiled_rules = compiled
    _compiled_rules_at = now
    return compiled


class IntentClassifier:
    """Classify intent from text. Uses rules first; optional ML model (scikit-learn pipeline) for fallback."""

    def __init__(self, use_ml: bool = False):
        self._use_ml = use_ml
        self._model = None
        self._model_classes: list[str] | None = None  # label order for predict_proba
        if use_ml:
            self._load_ml_model()

    def _load_ml_model(self) -> None:
        """Load scikit-learn pipeline from joblib (TfidfVectorizer + classifier with predict_proba)."""
        path = Path(settings.intent_model_path)
        if not path.is_file():
            logger.info("intent_ml_model_not_found", path=str(path), hint="Run scripts/train_intent_model.py to create one")
            return
        try:
            import joblib
            pipeline = joblib.load(path)
            # Expect a pipeline with .predict() and .predict_proba(); get class labels from the classifier
            if not hasattr(pipeline, "predict") or not hasattr(pipeline, "predict_proba"):
                logger.warning("intent_ml_model_invalid", path=str(path), reason="missing predict/predict_proba")
                return
            # Get classes from the last step (classifier)
            if hasattr(pipeline, "classes_"):
                self._model_classes = list(pipeline.classes_)
            else:
                last_step = pipeline.steps[-1][1] if hasattr(pipeline, "steps") else pipeline
                self._model_classes = getattr(last_step, "classes_", None)
                if self._model_classes is not None:
                    self._model_classes = list(self._model_classes)
            self._model = pipeline
            logger.info("intent_ml_model_loaded", path=str(path), classes=self._model_classes)
        except Exception as e:
            logger.warning("intent_ml_model_load_failed", path=str(path), error=str(e))

    def classify(self, text: str, context: str = "") -> tuple[str, float]:
        """Returns (intent, confidence). Tries rules first; if use_ml and model loaded, uses ML for fallback."""
        combined = f"{context} {text}".strip()
        # 1) Rule-based first (fast)
        rules = _get_compiled_rules()
        for pattern, intent in rules:
            if pattern.search(combined):
                return (intent, 0.85)
        # 2) ML model fallback when no rule matched
        if self._model is not None:
            try:
                pred = self._model.predict([combined])
                intent = str(pred[0])
                probs = self._model.predict_proba([combined])[0]
                if self._model_classes and intent in self._model_classes:
                    idx = self._model_classes.index(intent)
                    confidence = float(probs[idx])
                else:
                    confidence = float(probs.max()) if probs.size else 0.0
                return (intent, confidence)
            except Exception as e:
                logger.warning("intent_ml_predict_failed", error=str(e))
        return ("unknown", 0.0)


_classifier: IntentClassifier | None = None


def get_intent_classifier() -> IntentClassifier:
    global _classifier
    if _classifier is None:
        use_ml = settings.intent_use_ml
        _classifier = IntentClassifier(use_ml=use_ml)
        logger.debug("intent_classifier_initialized", use_ml=use_ml)
    return _classifier
