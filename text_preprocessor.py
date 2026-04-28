import re
import emoji
from typing import Dict, Any, List
import logging
from config import Config

logger = logging.getLogger(__name__)

class TextPreprocessor:
    def __init__(self):
        self.currency_patterns = [
            (r'(\d+(?:\.\d+)?)\s*m(?:illion)?', lambda m: float(m.group(1)) * 1000000),
            (r'(\d+(?:\.\d+)?)\s*k(?:sh)?', lambda m: float(m.group(1)) * 1000),
            (r'(\d+(?:,\d+)*)\s*shillings?', lambda m: float(m.group(1).replace(',', ''))),
            (r'ksh\s*(\d+(?:,\d+)*)', lambda m: float(m.group(1).replace(',', ''))),
            (r'kes\s*(\d+(?:,\d+)*)', lambda m: float(m.group(1).replace(',', ''))),
        ]
        
        self.size_patterns = [
            (r'(\d+(?:\.\d+)?)\s*acre', lambda m: float(m.group(1)) * 4046.86),
            (r'(\d+(?:\.\d+)?)\s*sqm', lambda m: float(m.group(1))),
            (r'(\d+(?:\.\d+)?)\s*m2', lambda m: float(m.group(1))),
            (r'(\d+)x(\d+)', lambda m: float(m.group(1)) * float(m.group(2)) * 0.09),  # 50x100 in feet to sqm
            (r'quarter\s*acre', lambda m: 4046.86 / 4),
            (r'eighth\s*acre', lambda m: 4046.86 / 8),
            (r'(\d+(?:\.\d+)?)\s*ha', lambda m: float(m.group(1)) * 10000),
        ]

        # Expanded Kenyan locations list (100+)
        self.locations = [
            # Major cities
            'nairobi', 'mombasa', 'kisumu', 'nakuru', 'eldoret',
            # Nairobi neighborhoods
            'westlands', 'kilimani', 'kileleshwa', 'lavington', 'muthaiga',
            'ridgeways', 'gigiri', 'embakasi', 'kasarani', 'dandora',
            'kayole', 'umoja', 'buruburu', 'donholm', 'south b', 'south c',
            'kibera', 'kawangware', 'dagoretti', 'kangemi', 'parklands',
            'highridge', 'karen', 'langata', 'runda', 'loresho', 'spring valley',
            'kilimani', 'woodley', 'hurlingham', 'upperhill', 'industrial area',
            'eastleigh', 'mathare', 'pangani', 'ngara', 'roysambu',
            'zimmerman', 'githurai', 'kahawa', 'mwiki',
            # Satellite towns
            'kitengela', 'rongai', 'athi river', 'syokimau', 'mlolongo',
            'ruiru', 'juja', 'thika', 'limuru', 'kikuyu', 'ngong',
            'kiserian', 'kajiado', 'kiambu', 'gatundu', 'kenol',
            'utawala', 'joska', 'kamulu', 'ruai', 'kangundo',
            # Coast
            'malindi', 'diani', 'watamu', 'kilifi', 'lamu', 'voi',
            'mtwapa', 'nyali', 'bamburi', 'shanzu', 'ukunda',
            # Central
            'nyeri', 'murang\'a', 'kerugoya', 'karatina', 'othaya',
            'nanyuki', 'naro moru', 'mweiga',
            # Rift Valley
            'naivasha', 'gilgil', 'narok', 'bomet', 'kericho',
            'nandi', 'baringo', 'marigat', 'kabarnet',
            # Eastern
            'machakos', 'meru', 'embu', 'chuka', 'isiolo',
            'makueni', 'wote', 'kitui',
            # Western
            'bungoma', 'kakamega', 'webuye', 'mumias',
            # Nyanza
            'homa bay', 'migori', 'kisii', 'keroka',
            # Specific areas commonly listed
            'konza', 'kimuka', 'matasia', 'bulbul', 'rimpa',
            'acacia', 'yukos', 'namanga road', 'mombasa road',
            'kangundo road', 'thika road', 'waiyaki way',
        ]
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
        
        # Remove emojis
        text = emoji.demojize(text)
        text = re.sub(r':[a-z_]+:', '', text)
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters but keep important ones
        text = re.sub(r'[^\w\s\.\,\-\+\(\)\/]', ' ', text)
        
        # Convert to lowercase
        text = text.lower().strip()
        
        return text
    
    def extract_price(self, text: str) -> float:
        """Extract price from text"""
        for pattern, converter in self.currency_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return converter(match)
                except (ValueError, AttributeError):
                    continue
        return None
    
    def extract_size_sqm(self, text: str) -> float:
        """Extract plot size in square meters"""
        for pattern, converter in self.size_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return converter(match)
                except (ValueError, AttributeError):
                    continue
        return None
    
    def extract_location(self, text: str) -> str:
        """Extract location information"""
        text_lower = text.lower()
        found_locations = []
        
        for location in self.locations:
            if location in text_lower:
                found_locations.append(location.title())
        
        # Return the most specific location (longest match)
        if found_locations:
            return max(found_locations, key=len)
        
        return None

    def extract_amenities(self, text: str) -> Dict[str, Any]:
        """
        Extract proximity / amenity features from text.
        
        Returns a dict with boolean flags for each amenity category
        and a list of matched keywords.
        """
        if not text:
            return {'amenity_flags': {}, 'amenity_keywords': []}
        
        text_lower = text.lower()
        amenity_flags = {}
        matched_keywords = []
        
        for category, keywords in Config.AMENITY_KEYWORDS.items():
            found = False
            for keyword in keywords:
                if keyword in text_lower:
                    found = True
                    matched_keywords.append(keyword)
            amenity_flags[category] = found
        
        return {
            'amenity_flags': amenity_flags,
            'amenity_keywords': matched_keywords,
            'amenity_count': len(matched_keywords),
            # Convenience booleans for the most important amenities
            'has_road_access': amenity_flags.get('road_access', False),
            'has_title': amenity_flags.get('title_status', False),
            'has_water': amenity_flags.get('water', False),
            'has_electricity': amenity_flags.get('electricity', False),
            'has_security': amenity_flags.get('security', False),
            'near_school': amenity_flags.get('education', False),
            'near_hospital': amenity_flags.get('health', False),
            'near_shopping': amenity_flags.get('shopping', False),
            'near_transport': amenity_flags.get('transport', False),
        }
    
    def extract_features(self, text: str) -> Dict[str, Any]:
        """Extract all features from text"""
        if not text:
            return {}
        
        cleaned_text = self.clean_text(text)
        
        # Core extractions
        price = self.extract_price(cleaned_text)
        size_sqm = self.extract_size_sqm(cleaned_text)
        location = self.extract_location(cleaned_text)
        
        # Amenity extraction (run on both original and cleaned for coverage)
        amenities = self.extract_amenities(cleaned_text)
        
        features = {
            'original_text': text,
            'cleaned_text': cleaned_text,
            'price': price,
            'size_sqm': size_sqm,
            'location': location,
            'has_price': bool(price),
            'has_size': bool(size_sqm),
            'has_location': bool(location),
            # Amenity features
            **amenities,
        }
        
        return features
