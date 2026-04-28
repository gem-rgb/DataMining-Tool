import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Telegram API
    TELEGRAM_API_ID = os.getenv('TELEGRAM_API_ID')
    TELEGRAM_API_HASH = os.getenv('TELEGRAM_API_HASH')
    TELEGRAM_PHONE_NUMBER = os.getenv('TELEGRAM_PHONE_NUMBER')
    
    # WhatsApp Configuration
    # Comma-separated list of exported WhatsApp chat .txt file paths
    WHATSAPP_CHAT_FILES = [
        f.strip() for f in os.getenv('WHATSAPP_CHAT_FILES', '').split(',') if f.strip()
    ]
    
    # Feature Toggles
    USE_NLP = os.getenv('USE_NLP', 'false').lower() == 'true'
    GEOCODING_ENABLED = os.getenv('GEOCODING_ENABLED', 'true').lower() == 'true'
    
    # Channel Reputation
    CHANNEL_RATINGS_FILE = os.getenv('CHANNEL_RATINGS_FILE', 'channel_ratings.json')
    
    # Scoring thresholds
    MIN_RELEVANCE_SCORE = float(os.getenv('MIN_RELEVANCE_SCORE', 0.3))
    MIN_COMPLETENESS_SCORE = float(os.getenv('MIN_COMPLETENESS_SCORE', 0.5))
    MIN_OVERALL_SCORE = float(os.getenv('MIN_OVERALL_SCORE', 0.6))
    
    # Data collection settings
    MAX_MESSAGES_PER_CHANNEL = int(os.getenv('MAX_MESSAGES_PER_CHANNEL', 1000))
    MESSAGE_AGE_DAYS = int(os.getenv('MESSAGE_AGE_DAYS', 30))
    
    # Output settings
    OUTPUT_FILE = os.getenv('OUTPUT_FILE', 'land_prices_dataset.xlsx')
    
    # Land-related keywords for relevance scoring
    LAND_KEYWORDS = [
        'plot', 'acre', 'land', 'title', 'deed', 'property', 'real estate',
        '50x100', '100x100', 'quarter acre', 'eighth acre', 'sqm', 'sq meters',
        'ready title', 'title deed', 'freehold', 'leasehold'
    ]
    
    # Location indicators
    LOCATION_KEYWORDS = [
        'near', 'along', 'close to', 'opposite', 'behind', 'next to',
        'tarmac', 'main road', 'highway', 'junction', 'stage'
    ]
    
    # Amenity / proximity keywords (grouped by category)
    AMENITY_KEYWORDS = {
        'road_access': [
            'near tarmac', 'tarmac road', 'tarmac frontage', 'along highway',
            'main road', 'murram road', 'all weather road', 'access road',
            'road frontage', 'bypass', 'expressway'
        ],
        'title_status': [
            'ready title', 'title deed', 'freehold', 'leasehold',
            'clean title', 'original title', 'title ready',
            'sectional title', 'allotment letter'
        ],
        'water': [
            'borehole', 'water available', 'piped water', 'water connection',
            'dam', 'river frontage', 'water supply', 'well'
        ],
        'electricity': [
            'electricity', 'power line', 'power available', 'kplc',
            'transformer nearby', 'solar'
        ],
        'education': [
            'near school', 'next to school', 'near university', 'near college',
            'school nearby'
        ],
        'health': [
            'near hospital', 'near clinic', 'health center', 'dispensary',
            'hospital nearby'
        ],
        'shopping': [
            'near mall', 'shopping center', 'market', 'supermarket',
            'near shopping', 'commercial area', 'trading center'
        ],
        'transport': [
            'near stage', 'matatu route', 'bus stop', 'sgr station',
            'railway', 'airport nearby'
        ],
        'security': [
            'gated community', 'perimeter wall', 'security', 'controlled access',
            'gated estate', 'fenced'
        ],
    }
    
    # Spam indicators
    SPAM_KEYWORDS = [
        'cheapest', 'urgent sale', 'fire sale', 'liquidation', 'bank sale',
        'distress sale', 'must sell', 'moving out', 'relocating'
    ]
    
    # Currency patterns
    CURRENCY_PATTERNS = [
        r'(\d+(?:\.\d+)?)\s*m(?:illion)?',
        r'(\d+(?:\.\d+)?)\s*k(?:sh)?',
        r'(\d+(?:,\d+)*)\s*shillings?',
        r'ksh\s*(\d+(?:,\d+)*)',
        r'kes\s*(\d+(?:,\d+)*)'
    ]
