#!/usr/bin/env python3
"""
Optional NLP Extraction Layer
Uses spaCy for enhanced named entity recognition when available.
Falls back gracefully to regex-only extraction when disabled or unavailable.

Toggle via USE_NLP=true in .env
"""

import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class NLPExtractor:
    """Optional spaCy-based NLP extractor for enhanced entity recognition."""

    def __init__(self, model_name: str = 'en_core_web_sm'):
        self.nlp = None
        self.model_name = model_name
        self.available = False
        self._initialize()

    def _initialize(self):
        """Try to load spaCy model. Fail gracefully if unavailable."""
        try:
            import spacy
            self.nlp = spacy.load(self.model_name)
            self.available = True
            logger.info(f"spaCy NLP model '{self.model_name}' loaded successfully")
        except ImportError:
            logger.info("spaCy not installed. NLP extraction disabled, using regex fallback.")
            self.available = False
        except OSError:
            logger.info(
                f"spaCy model '{self.model_name}' not found. "
                f"Install with: python -m spacy download {self.model_name}"
            )
            self.available = False

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Extract named entities from text using spaCy.

        Returns dict with entity types as keys and lists of entity texts as values.
        Entity types: GPE (locations), MONEY (prices), QUANTITY (sizes), ORG, PERSON
        """
        if not self.available or not text:
            return {}

        doc = self.nlp(text)
        entities: Dict[str, List[str]] = {}

        for ent in doc.ents:
            label = ent.label_
            if label not in entities:
                entities[label] = []
            entities[label].append(ent.text)

        return entities

    def extract_locations_nlp(self, text: str) -> List[str]:
        """Extract location entities (GPE, LOC) from text."""
        if not self.available or not text:
            return []

        doc = self.nlp(text)
        locations = []

        for ent in doc.ents:
            if ent.label_ in ('GPE', 'LOC', 'FAC'):
                locations.append(ent.text)

        return locations

    def extract_money_nlp(self, text: str) -> List[str]:
        """Extract monetary values from text."""
        if not self.available or not text:
            return []

        doc = self.nlp(text)
        return [ent.text for ent in doc.ents if ent.label_ == 'MONEY']

    def extract_quantities_nlp(self, text: str) -> List[str]:
        """Extract quantity/measurement entities from text."""
        if not self.available or not text:
            return []

        doc = self.nlp(text)
        return [ent.text for ent in doc.ents if ent.label_ in ('QUANTITY', 'CARDINAL')]

    def enhance_features(self, text: str, regex_features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enhance regex-extracted features with NLP entities.

        If spaCy finds a location/price that regex missed, it fills the gap.
        Regex results take priority (they're more precise for Kenyan formats).
        """
        if not self.available or not text:
            return regex_features

        enhanced = dict(regex_features)

        # If regex didn't find a location, try NLP
        if not enhanced.get('location'):
            nlp_locations = self.extract_locations_nlp(text)
            if nlp_locations:
                # Use the longest match (most specific)
                best_location = max(nlp_locations, key=len)
                enhanced['location'] = best_location
                enhanced['has_location'] = True
                enhanced['location_source'] = 'nlp'
                logger.debug(f"NLP found location regex missed: {best_location}")

        # Add NLP entities as supplementary data
        entities = self.extract_entities(text)
        enhanced['nlp_entities'] = entities

        return enhanced
