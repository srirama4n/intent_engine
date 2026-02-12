"""Entity extraction: spaCy NER + Matcher + regex patterns from MongoDB (Dialogflow CX style)."""
import re
import time
from typing import Any

from app.core.logging import get_logger
from app.core.dialogue_config import get_regex_patterns, get_matcher_patterns

logger = get_logger(__name__)

# Lazy load spaCy to avoid import-time model load
_nlp = None
_matcher = None
_matcher_at: float = 0
_MATCHER_TTL = 60

# Compiled regex from config; cache for 60s to avoid recompiling every request
_compiled_regex_cache: dict[str, re.Pattern] | None = None
_compiled_regex_at: float = 0
_COMPILED_REGEX_TTL = 60


def _get_compiled_regex_patterns() -> dict[str, re.Pattern]:
    """Build name -> compiled Pattern from dialogue_config.regex_patterns or defaults. Cached."""
    global _compiled_regex_cache, _compiled_regex_at
    now = time.monotonic()
    if _compiled_regex_cache is not None and (now - _compiled_regex_at) < _COMPILED_REGEX_TTL:
        return _compiled_regex_cache
    patterns = get_regex_patterns()
    compiled = {}
    for p in patterns:
        name = p.get("name")
        regex_str = p.get("regex")
        if not name or not regex_str:
            continue
        try:
            compiled[name] = re.compile(regex_str, re.IGNORECASE if "date" in name or "amount" in name else 0)
        except re.error as e:
            logger.warning("regex_pattern_compile_skipped", name=name, error=str(e))
    _compiled_regex_cache = compiled
    _compiled_regex_at = now
    return compiled


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            import spacy
            _nlp = spacy.load("en_core_web_trf")
            logger.info("nlp_model_loaded", model="en_core_web_trf")
        except OSError as e1:
            logger.warning("nlp_model_trf_not_found", error=str(e1), trying="en_core_web_sm")
            try:
                import spacy
                _nlp = spacy.load("en_core_web_sm")
                logger.info("nlp_model_loaded", model="en_core_web_sm")
            except OSError as e2:
                _nlp = None
                logger.warning("nlp_model_unavailable", error=str(e2), fallback="regex_only")
    return _nlp


def _get_matcher():
    global _matcher, _matcher_at
    nlp = _get_nlp()
    if nlp is None:
        return None
    now = time.monotonic()
    if _matcher is not None and (now - _matcher_at) < _MATCHER_TTL:
        return _matcher
    from spacy.matcher import Matcher
    _matcher = Matcher(nlp.vocab)
    for entry in get_matcher_patterns():
        label_id = entry.get("id")
        patterns = entry.get("patterns")
        if not label_id or not patterns:
            continue
        try:
            _matcher.add(label_id, patterns)
        except Exception as e:
            logger.warning("matcher_pattern_skipped", id=label_id, error=str(e))
    _matcher_at = now
    logger.debug("nlp_matcher_initialized", source="db")
    return _matcher


class EntityExtractor:
    """Combine spaCy NER, rule-based Matcher, and regex. Regex patterns from dialogue_config collection."""

    def process(self, text: str) -> dict[str, Any]:
        """
        Returns dict with:
          - entities: list of (text, label) from spaCy NER
          - matched: list of (span_text, pattern_id) from Matcher
          - regex: dict of pattern_name -> first match (group 1)
        """
        result: dict[str, Any] = {"entities": [], "matched": [], "regex": {}}

        nlp = _get_nlp()
        if nlp:
            try:
                doc = nlp(text)
                result["entities"] = [(ent.text, ent.label_) for ent in doc.ents]
                matcher = _get_matcher()
                if matcher:
                    for mid, start, end in matcher(doc):
                        result["matched"].append((doc[start:end].text, nlp.vocab.strings[mid]))
            except Exception as e:
                logger.warning("nlp_process_error", text_preview=text[:50], error=str(e))
                result["entities"] = []
        else:
            result["entities"] = []

        patterns = _get_compiled_regex_patterns()
        for name, pattern in patterns.items():
            m = pattern.search(text)
            if m:
                result["regex"][name] = m.group(1).strip() if m.lastindex else m.group(0).strip()

        return result


_extractor: EntityExtractor | None = None


def get_entity_extractor() -> EntityExtractor:
    global _extractor
    if _extractor is None:
        _extractor = EntityExtractor()
    return _extractor
