import pandas as pd
import numpy as np
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import logging
from text_preprocessor import TextPreprocessor
from scoring_system import ScoringSystem
from config import Config

logger = logging.getLogger(__name__)

# Conditional imports
try:
    from geocoder import Geocoder
    GEOCODER_AVAILABLE = True
except ImportError:
    GEOCODER_AVAILABLE = False

try:
    from nlp_extractor import NLPExtractor
    NLP_AVAILABLE = True
except ImportError:
    NLP_AVAILABLE = False


class DataProcessor:
    def __init__(self):
        self.preprocessor = TextPreprocessor()
        self.scorer = ScoringSystem()
        self.processed_data = []
        self.deduplicated_data = []
        
        # Initialize geocoder if enabled
        self.geocoder = None
        if Config.GEOCODING_ENABLED and GEOCODER_AVAILABLE:
            self.geocoder = Geocoder()
            logger.info("Geocoder initialized")
        
        # Initialize NLP extractor if enabled
        self.nlp_extractor = None
        if Config.USE_NLP and NLP_AVAILABLE:
            self.nlp_extractor = NLPExtractor()
            if self.nlp_extractor.available:
                logger.info("NLP extractor initialized")
            else:
                self.nlp_extractor = None
    
    def process_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process raw messages and extract features"""
        processed = []
        
        for message in messages:
            try:
                # Extract features (regex-based)
                features = self.preprocessor.extract_features(message.get('text', ''))
                
                # Enhance with NLP if available
                if self.nlp_extractor:
                    features = self.nlp_extractor.enhance_features(
                        message.get('text', ''), features
                    )
                
                # Add source field (telegram/whatsapp)
                features['source'] = message.get('source', 'telegram')
                
                # Compute scores
                scores = self.scorer.compute_overall_score(message, features)
                
                # Combine data
                processed_item = {
                    **message,
                    **features,
                    **scores
                }
                
                # Check if should be included
                if self.scorer.should_include_in_dataset(scores):
                    processed.append(processed_item)
                    
            except Exception as e:
                logger.error(f"Error processing message {message.get('id')}: {e}")
                continue
        
        self.processed_data = processed
        logger.info(f"Processed {len(messages)} messages, kept {len(processed)}")
        return processed
    
    def remove_duplicates(self, similarity_threshold: float = 0.9) -> List[Dict[str, Any]]:
        """Remove duplicate listings using text similarity"""
        if not self.processed_data:
            return []
        
        # Extract cleaned texts
        texts = [item.get('cleaned_text', '') for item in self.processed_data]
        
        if not texts or all(not t for t in texts):
            return self.processed_data
        
        # Compute TF-IDF vectors
        vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        
        try:
            tfidf_matrix = vectorizer.fit_transform(texts)
        except ValueError:
            # If all texts are empty or stop words only
            logger.warning("Could not compute TF-IDF. Skipping deduplication.")
            self.deduplicated_data = self.processed_data
            return self.processed_data
        
        # Compute similarity matrix
        similarity_matrix = cosine_similarity(tfidf_matrix)
        
        # Track post frequency for repeated-post penalty
        post_frequency = [1] * len(self.processed_data)
        
        # Find duplicates
        to_remove = set()
        n = len(self.processed_data)
        
        for i in range(n):
            if i in to_remove:
                continue
                
            for j in range(i + 1, n):
                if j in to_remove:
                    continue
                
                if similarity_matrix[i, j] > similarity_threshold:
                    # Track frequency for credibility penalty
                    post_frequency[i] += 1
                    post_frequency[j] += 1
                    
                    # Keep the one with higher overall score
                    score_i = self.processed_data[i].get('overall_score', 0)
                    score_j = self.processed_data[j].get('overall_score', 0)
                    
                    if score_j > score_i:
                        to_remove.add(i)
                    else:
                        to_remove.add(j)
        
        # Apply repeated-post penalty to credibility scores of kept items
        for i, item in enumerate(self.processed_data):
            if i not in to_remove and post_frequency[i] > 1:
                item['post_frequency'] = post_frequency[i]
                # Recompute credibility with frequency penalty
                features = {k: item.get(k) for k in [
                    'location', 'price', 'amenity_count',
                    'has_price', 'has_size', 'has_location'
                ]}
                new_credibility = self.scorer.compute_credibility_score(
                    item, features, post_frequency=post_frequency[i]
                )
                item['credibility_score'] = new_credibility
        
        # Remove duplicates
        deduplicated = [item for i, item in enumerate(self.processed_data) if i not in to_remove]
        
        self.deduplicated_data = deduplicated
        logger.info(f"Removed {len(to_remove)} duplicates, kept {len(deduplicated)}")
        
        return deduplicated
    
    def validate_prices(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate and filter unrealistic prices"""
        validated = []
        
        for item in data:
            price = item.get('price')
            size_sqm = item.get('size_sqm')
            
            if price is None:
                continue
            
            # Check price range
            if price < 10000 or price > 100000000:  # Unrealistic prices
                continue
            
            # Calculate price per sqm if size is available
            if size_sqm and size_sqm > 0:
                price_per_sqm = price / size_sqm
                
                # Check if price per sqm is realistic (100 KES to 100,000 KES per sqm)
                if price_per_sqm < 100 or price_per_sqm > 100000:
                    continue
                
                item['price_per_sqm'] = price_per_sqm
            
            validated.append(item)
        
        logger.info(f"Validated prices: {len(validated)} out of {len(data)}")
        return validated
    
    def normalize_locations(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize and enhance location data using geocoder"""
        for item in data:
            location = item.get('location', '')
            
            if not location:
                continue
            
            if self.geocoder:
                # Use geocoder for coordinates and region
                geo_data = self.geocoder.geocode_with_region(location)
                item['lat'] = geo_data.get('lat')
                item['lng'] = geo_data.get('lng')
                item['region'] = geo_data.get('region')
                item['normalized_location'] = geo_data.get('normalized_location')
            else:
                # Fallback: static mapping (legacy behavior)
                location_mapping = {
                    'nairobi': {'lat': -1.2921, 'lng': 36.8219, 'region': 'Nairobi'},
                    'mombasa': {'lat': -4.0435, 'lng': 39.6682, 'region': 'Coast'},
                    'kisumu': {'lat': -0.0917, 'lng': 34.7680, 'region': 'Western'},
                    'nakuru': {'lat': -0.3031, 'lng': 36.0693, 'region': 'Rift Valley'},
                    'eldoret': {'lat': 0.5143, 'lng': 35.2698, 'region': 'Rift Valley'},
                    'kitengela': {'lat': -1.4843, 'lng': 36.9535, 'region': 'Kajiado'},
                    'thika': {'lat': -1.0364, 'lng': 37.0745, 'region': 'Central'},
                    'machakos': {'lat': -1.5178, 'lng': 37.2638, 'region': 'Eastern'},
                    'kajiado': {'lat': -1.8466, 'lng': 36.7810, 'region': 'Kajiado'},
                }
                
                location_lower = location.lower()
                for loc_name, loc_data in location_mapping.items():
                    if loc_name in location_lower:
                        item['lat'] = loc_data['lat']
                        item['lng'] = loc_data['lng']
                        item['region'] = loc_data['region']
                        item['normalized_location'] = loc_name.title()
                        break
        
        return data
    
    def compute_confidence_scores(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Compute confidence scores for ML model training"""
        for item in data:
            overall_score = item.get('overall_score', 0)
            
            # Data quality factors
            has_price = item.get('has_price', False)
            has_size = item.get('has_size', False)
            has_location = item.get('has_location', False)
            has_media = item.get('has_media', False)
            has_title = item.get('has_title', False)
            amenity_count = item.get('amenity_count', 0)
            
            # Quality factor (0-1) — enhanced with amenity data
            quality_factor = (
                0.25 * has_price +
                0.25 * has_size +
                0.15 * has_location +
                0.15 * has_media +
                0.10 * has_title +
                0.10 * min(amenity_count / 5, 1.0)  # Normalize amenity count
            )
            
            # Final confidence score
            confidence = overall_score * quality_factor
            item['confidence_score'] = round(confidence, 4)
        
        return data
    
    def get_final_dataset(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Get final processed dataset"""
        # Process messages
        processed = self.process_messages(messages)
        
        if not processed:
            return []
        
        # Remove duplicates
        deduplicated = self.remove_duplicates()
        
        # Validate prices
        validated = self.validate_prices(deduplicated)
        
        # Normalize locations
        normalized = self.normalize_locations(validated)
        
        # Compute confidence scores
        final_data = self.compute_confidence_scores(normalized)
        
        # Sort by overall score (descending)
        final_data.sort(key=lambda x: x.get('overall_score', 0), reverse=True)
        
        logger.info(f"Final dataset contains {len(final_data)} listings")
        return final_data
    
    def get_statistics(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get dataset statistics"""
        if not data:
            return {}
        
        prices = [item.get('price') for item in data if item.get('price')]
        sizes = [item.get('size_sqm') for item in data if item.get('size_sqm')]
        
        # Source breakdown
        sources = {}
        for item in data:
            src = item.get('source', 'telegram')
            sources[src] = sources.get(src, 0) + 1
        
        # Amenity coverage
        amenity_coverage = {
            'road_access': sum(1 for item in data if item.get('has_road_access')),
            'title_deed': sum(1 for item in data if item.get('has_title')),
            'water': sum(1 for item in data if item.get('has_water')),
            'electricity': sum(1 for item in data if item.get('has_electricity')),
        }
        
        stats = {
            'total_listings': len(data),
            'listings_with_price': len(prices),
            'listings_with_size': len(sizes),
            'avg_price': np.mean(prices) if prices else 0,
            'median_price': np.median(prices) if prices else 0,
            'min_price': min(prices) if prices else 0,
            'max_price': max(prices) if prices else 0,
            'avg_size': np.mean(sizes) if sizes else 0,
            'median_size': np.median(sizes) if sizes else 0,
            'avg_score': np.mean([item.get('overall_score', 0) for item in data]),
            'locations': list(set([item.get('location') for item in data if item.get('location')])),
            'data_sources': sources,
            'amenity_coverage': amenity_coverage,
        }
        
        return stats
