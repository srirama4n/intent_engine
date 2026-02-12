"""NLP Service: spaCy NER, rule-based matcher, entity extraction."""

from app.nlp.entity_extraction import EntityExtractor, get_entity_extractor

__all__ = ["EntityExtractor", "get_entity_extractor"]
