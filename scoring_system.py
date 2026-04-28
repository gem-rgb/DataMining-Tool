import re
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List
from pathlib import Path
import numpy as np
from config import Config
import logging

logger = logging.getLogger(__name__)

class ScoringSystem:
    def __init__(self):
        self.land_keywords = Config.LAND_KEYWORDS
        self.location_keywords = Config.LOCATION_KEYWORDS
        self.spam_keywords = Config.SPAM_KEYWORDS
        self.channel_ratings = self._load_channel_ratings()
    
    def _load_channel_ratings(self) -> Dict[str, float]:
        """Load channel reputation ratings from JSON file."""
        ratings_file = Path(Config.CHANNEL_RATINGS_FILE)
        if ratings_file.exists():
            try:
                with open(ratings_file, 'r') as f:
                    data = json.load(f)
                    ratings = data.get('channels', {})
                    self._default_rating = data.get('default_score', 0.4)
                    logger.info(f"Loaded {len(ratings)} channel ratings from {ratings_file}")
                    return ratings
            except (json.JSONDecodeError, Exception) as e:
                logger.warning(f"Could not load channel ratings: {e}")
        
        self._default_rating = 0.4
        return {}
    
    def get_channel_reputation(self, channel_name: str) -> float:
        """Get reputation score for a channel from the ratings file."""
        if not channel_name:
            return self._default_rating
        
        # Try exact match first
        if channel_name in self.channel_ratings:
            return self.channel_ratings[channel_name]
        
        # Try case-insensitive match
        channel_lower = channel_name.lower()
        for name, score in self.channel_ratings.items():
            if name.lower() == channel_lower:
                return score
        
        # Heuristic fallback: check for trust indicators in channel name
        if any(word in channel_lower for word in ['official', 'verified', 'premium']):
            return 0.7
        
        return self._default_rating
    
    def compute_relevance_score(self, text: str) -> float:
        """Compute relevance score (0-1) based on land-related keywords"""
        if not text:
            return 0.0
        
        text_lower = text.lower()
        matched_keywords = 0
        
        for keyword in self.land_keywords:
            if keyword in text_lower:
                matched_keywords += 1
        
        # Normalize by total keywords
        relevance = matched_keywords / len(self.land_keywords)
        return min(relevance, 1.0)
    
    def compute_completeness_score(self, features: Dict[str, Any]) -> float:
        """Compute completeness score (0-1) based on required fields"""
        required_fields = ['has_price', 'has_size', 'has_location']
        present_fields = sum(1 for field in required_fields if features.get(field, False))
        
        completeness = present_fields / len(required_fields)
        return completeness
    
    def compute_credibility_score(
        self,
        message_data: Dict[str, Any],
        features: Dict[str, Any],
        post_frequency: int = 1
    ) -> float:
        """
        Compute credibility score (0-1) based on various factors.
        
        Args:
            message_data: Raw message metadata
            features: Extracted features
            post_frequency: Number of near-identical posts found across channels
                            (used for repeated-post penalty)
        """
        score = 0.0
        
        # Has media (images) - increases credibility
        if message_data.get('has_media', False):
            score += 0.2
        
        # Has specific location (not vague)
        location = features.get('location')
        if location and len(location) > 3:
            score += 0.3
        
        # Has views (indicates engagement)
        views = message_data.get('views', 0)
        if views and views > 10:
            score += 0.1
        
        # Channel reputation (from configurable ratings file)
        channel_name = message_data.get('channel', '')
        reputation = self.get_channel_reputation(channel_name)
        score += 0.2 * reputation
        
        # Has realistic price range
        price = features.get('price')
        if price and 50000 <= price <= 50000000:  # Realistic land price range in KES
            score += 0.2
        
        # Repeated-post penalty: if near-identical message posted N times, penalize
        if post_frequency > 1:
            repeat_penalty = 0.05 * (post_frequency - 1)
            score -= min(repeat_penalty, 0.3)  # Cap the penalty at 0.3
        
        # Amenity bonus: listings with verifiable amenity details are more credible
        amenity_count = features.get('amenity_count', 0)
        if amenity_count >= 3:
            score += 0.1
        elif amenity_count >= 1:
            score += 0.05
        
        return max(0, min(score, 1.0))
    
    def compute_freshness_score(self, message_date: datetime) -> float:
        """Compute freshness score (0-1) - newer posts score higher"""
        now = datetime.now()
        
        # Handle timezone-aware datetimes
        if message_date.tzinfo is not None:
            try:
                message_date = message_date.replace(tzinfo=None)
            except Exception:
                pass
        
        age_days = (now - message_date).days
        
        # Exponential decay with lambda = 0.1
        lambda_decay = 0.1
        freshness = np.exp(-lambda_decay * max(age_days, 0))
        
        return min(freshness, 1.0)
    
    def compute_spam_penalty(self, text: str, original_text: str = None) -> float:
        """
        Compute spam penalty (0-1) - higher means more spammy.
        
        Args:
            text: Cleaned/preprocessed text
            original_text: Original raw text (used for emoji/caps detection)
        """
        if not text:
            return 0.0
        
        penalty = 0.0
        text_lower = text.lower()
        
        # Use original text for format-based checks (caps, emojis)
        raw = original_text if original_text else text
        
        # ALL CAPS detection (on original text)
        if raw.isupper() and len(raw) > 20:
            penalty += 0.3
        elif len(raw) > 20:
            # Partial caps: check ratio of uppercase letters
            alpha_chars = [c for c in raw if c.isalpha()]
            if alpha_chars:
                caps_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)
                if caps_ratio > 0.7:
                    penalty += 0.2
        
        # Spam keywords
        spam_matches = sum(1 for keyword in self.spam_keywords if keyword in text_lower)
        penalty += spam_matches * 0.2
        
        # Excessive punctuation
        exclamation_count = raw.count('!')
        if exclamation_count > 3:
            penalty += 0.2
        
        # Excessive emojis (count on ORIGINAL text before emoji removal)
        if original_text:
            emoji_count = sum(1 for c in original_text if c in emoji.EMOJI_DATA)
            if emoji_count > 10:
                penalty += 0.3
            elif emoji_count > 5:
                penalty += 0.2
            elif emoji_count > 3:
                penalty += 0.1
        
        # Unusual formatting (multiple spaces, repeated characters)
        if re.search(r'\s{3,}', raw):
            penalty += 0.1
        
        if re.search(r'(.)\1{3,}', raw):
            penalty += 0.1
        
        # Unrealistic pricing hype
        hype_patterns = [
            r'(?:last|only)\s*\d+\s*(?:plots?|pieces?)\s*(?:left|remaining)',
            r'(?:don.?t|do not)\s*miss',
            r'once\s*in\s*a\s*lifetime',
            r'selling\s*fast',
        ]
        for pattern in hype_patterns:
            if re.search(pattern, text_lower):
                penalty += 0.1
        
        return min(penalty, 1.0)
    
    def compute_overall_score(self, message_data: Dict[str, Any], features: Dict[str, Any]) -> Dict[str, float]:
        """Compute overall quality score using weighted combination"""
        text = features.get('cleaned_text', '')
        original_text = features.get('original_text', '')
        message_date = message_data.get('date', datetime.now())
        
        # Compute individual scores
        relevance = self.compute_relevance_score(text)
        completeness = self.compute_completeness_score(features)
        credibility = self.compute_credibility_score(message_data, features)
        freshness = self.compute_freshness_score(message_date)
        spam_penalty = self.compute_spam_penalty(text, original_text)
        
        # Weighted combination
        overall_score = (
            0.3 * relevance +
            0.25 * completeness +
            0.2 * credibility +
            0.15 * freshness -
            0.1 * spam_penalty
        )
        
        # Ensure score is between 0 and 1
        overall_score = max(0, min(overall_score, 1))
        
        return {
            'relevance_score': relevance,
            'completeness_score': completeness,
            'credibility_score': credibility,
            'freshness_score': freshness,
            'spam_penalty': spam_penalty,
            'overall_score': overall_score
        }
    
    def should_include_in_dataset(self, scores: Dict[str, float]) -> bool:
        """Determine if message should be included in final dataset"""
        overall_score = scores.get('overall_score', 0)
        
        # Check minimum thresholds
        if overall_score < Config.MIN_OVERALL_SCORE:
            return False
        
        if scores.get('relevance_score', 0) < Config.MIN_RELEVANCE_SCORE:
            return False
        
        if scores.get('completeness_score', 0) < Config.MIN_COMPLETENESS_SCORE:
            return False
        
        return True
