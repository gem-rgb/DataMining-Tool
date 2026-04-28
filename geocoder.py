#!/usr/bin/env python3
"""
Geocoding Module
Converts location text to GPS coordinates using geopy (Nominatim)
with local JSON caching to avoid rate-limiting issues.
"""

import json
import time
from pathlib import Path
from typing import Optional, Tuple, Dict
import logging

logger = logging.getLogger(__name__)


class Geocoder:
    """Location text → GPS coordinates with caching and fallback."""

    # Static fallback coordinates for major Kenyan locations
    STATIC_COORDS = {
        'nairobi': (-1.2921, 36.8219),
        'mombasa': (-4.0435, 39.6682),
        'kisumu': (-0.0917, 34.7680),
        'nakuru': (-0.3031, 36.0693),
        'eldoret': (0.5143, 35.2698),
        'kitengela': (-1.4843, 36.9535),
        'thika': (-1.0364, 37.0745),
        'machakos': (-1.5178, 37.2638),
        'kajiado': (-1.8466, 36.7810),
        'ruiru': (-1.1458, 36.9606),
        'juja': (-1.1045, 37.0134),
        'limuru': (-1.1121, 36.6388),
        'kikuyu': (-1.2465, 36.6637),
        'ngong': (-1.3609, 36.6577),
        'karen': (-1.3226, 36.7088),
        'langata': (-1.3416, 36.7550),
        'westlands': (-1.2641, 36.8030),
        'kilimani': (-1.2920, 36.7880),
        'kileleshwa': (-1.2794, 36.7784),
        'lavington': (-1.2778, 36.7721),
        'rongai': (-1.3936, 36.7445),
        'athi river': (-1.4552, 36.9782),
        'syokimau': (-1.3755, 36.9350),
        'mlolongo': (-1.3916, 36.9370),
        'konza': (-1.7413, 37.1160),
        'nanyuki': (0.0068, 37.0724),
        'nyeri': (-0.4197, 36.9471),
        'meru': (0.0480, 37.6559),
        'malindi': (-3.2138, 40.1169),
        'diani': (-4.3172, 39.5782),
        'naivasaha': (-0.7157, 36.4311),
        'naivasha': (-0.7157, 36.4311),
        'gilgil': (-0.4934, 36.3220),
        'kiambu': (-1.1714, 36.8356),
        'gatundu': (-1.0059, 36.9068),
        'kangundo': (-1.3653, 37.2890),
        'embakasi': (-1.3235, 36.8985),
        'kasarani': (-1.2229, 36.8994),
        'utawala': (-1.2878, 36.9617),
        'joska': (-1.3195, 37.1117),
        'kamulu': (-1.2649, 37.0722),
        'ruai': (-1.2678, 37.0147),
        'kangemi': (-1.2654, 36.7452),
        'parklands': (-1.2599, 36.8117),
        'south b': (-1.3118, 36.8417),
        'south c': (-1.3178, 36.8299),
        'donholm': (-1.2996, 36.8808),
        'buruburu': (-1.2828, 36.8808),
        'umoja': (-1.2725, 36.8945),
        'kayole': (-1.2716, 36.9069),
        'dandora': (-1.2490, 36.8988),
        'githurai': (-1.1789, 36.9098),
        'kahawa': (-1.1893, 36.9243),
        'roysambu': (-1.2150, 36.8831),
        'zimmerman': (-1.2062, 36.8943),
        'mwiki': (-1.1943, 36.9099),
    }

    # Region mapping
    REGION_MAP = {
        'nairobi': 'Nairobi', 'mombasa': 'Coast', 'kisumu': 'Western',
        'nakuru': 'Rift Valley', 'eldoret': 'Rift Valley', 'kitengela': 'Kajiado',
        'thika': 'Central', 'machakos': 'Eastern', 'kajiado': 'Kajiado',
        'ruiru': 'Central', 'juja': 'Central', 'limuru': 'Central',
        'kikuyu': 'Central', 'ngong': 'Kajiado', 'karen': 'Nairobi',
        'langata': 'Nairobi', 'westlands': 'Nairobi', 'kilimani': 'Nairobi',
        'kileleshwa': 'Nairobi', 'lavington': 'Nairobi', 'rongai': 'Kajiado',
        'athi river': 'Machakos', 'syokimau': 'Machakos', 'mlolongo': 'Machakos',
        'konza': 'Machakos', 'nanyuki': 'Central', 'nyeri': 'Central',
        'meru': 'Eastern', 'malindi': 'Coast', 'diani': 'Coast',
        'naivasha': 'Rift Valley', 'gilgil': 'Rift Valley',
        'kiambu': 'Central', 'gatundu': 'Central', 'kangundo': 'Eastern',
        'embakasi': 'Nairobi', 'kasarani': 'Nairobi', 'utawala': 'Nairobi',
        'joska': 'Machakos', 'kamulu': 'Nairobi', 'ruai': 'Nairobi',
        'kangemi': 'Nairobi', 'parklands': 'Nairobi', 'south b': 'Nairobi',
        'south c': 'Nairobi', 'donholm': 'Nairobi', 'buruburu': 'Nairobi',
        'umoja': 'Nairobi', 'kayole': 'Nairobi', 'dandora': 'Nairobi',
        'githurai': 'Nairobi', 'kahawa': 'Nairobi', 'roysambu': 'Nairobi',
        'zimmerman': 'Nairobi', 'mwiki': 'Nairobi',
    }

    def __init__(self, cache_file: str = 'geocode_cache.json', use_api: bool = True):
        self.cache_file = Path(cache_file)
        self.use_api = use_api
        self.cache: Dict[str, Tuple[float, float]] = {}
        self._geolocator = None
        self._load_cache()

    def _load_cache(self):
        """Load cached geocoding results from disk."""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    raw = json.load(f)
                    self.cache = {k: tuple(v) for k, v in raw.items()}
                logger.info(f"Loaded {len(self.cache)} cached geocoding results")
            except (json.JSONDecodeError, Exception) as e:
                logger.warning(f"Could not load geocode cache: {e}")
                self.cache = {}

    def _save_cache(self):
        """Persist geocoding cache to disk."""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump({k: list(v) for k, v in self.cache.items()}, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not save geocode cache: {e}")

    def _get_geolocator(self):
        """Lazy-initialize the Nominatim geolocator."""
        if self._geolocator is None:
            try:
                from geopy.geocoders import Nominatim
                self._geolocator = Nominatim(
                    user_agent="land_price_data_collector_v1",
                    timeout=10
                )
            except ImportError:
                logger.warning("geopy not installed. Geocoding API disabled.")
                self.use_api = False
        return self._geolocator

    def geocode(self, location_text: str) -> Optional[Tuple[float, float]]:
        """
        Convert location text to (lat, lng) coordinates.

        Priority:
        1. Check local cache
        2. Check static fallback coords
        3. Query Nominatim API (if enabled)
        """
        if not location_text:
            return None

        location_key = location_text.lower().strip()

        # 1. Check cache
        if location_key in self.cache:
            return self.cache[location_key]

        # 2. Check static fallback
        for static_name, coords in self.STATIC_COORDS.items():
            if static_name in location_key or location_key in static_name:
                self.cache[location_key] = coords
                return coords

        # 3. Query Nominatim API
        if self.use_api:
            coords = self._geocode_api(location_text)
            if coords:
                self.cache[location_key] = coords
                self._save_cache()
                return coords

        return None

    def _geocode_api(self, location_text: str) -> Optional[Tuple[float, float]]:
        """Query Nominatim API for coordinates."""
        geolocator = self._get_geolocator()
        if geolocator is None:
            return None

        # Add "Kenya" suffix for better results
        query = f"{location_text}, Kenya"

        try:
            # Rate limit: Nominatim requires max 1 request/second
            time.sleep(1.1)
            result = geolocator.geocode(query)

            if result:
                coords = (result.latitude, result.longitude)
                logger.info(f"Geocoded '{location_text}' → {coords}")
                return coords
            else:
                logger.debug(f"No geocoding result for '{location_text}'")
                return None

        except Exception as e:
            logger.warning(f"Geocoding API error for '{location_text}': {e}")
            return None

    def get_region(self, location_text: str) -> Optional[str]:
        """Get the region/county for a location."""
        if not location_text:
            return None

        location_key = location_text.lower().strip()
        for name, region in self.REGION_MAP.items():
            if name in location_key or location_key in name:
                return region
        return None

    def geocode_with_region(self, location_text: str) -> Dict[str, Any]:
        """Get coordinates and region info for a location."""
        result = {
            'lat': None,
            'lng': None,
            'region': None,
            'normalized_location': None,
        }

        if not location_text:
            return result

        coords = self.geocode(location_text)
        if coords:
            result['lat'] = round(coords[0], 4)
            result['lng'] = round(coords[1], 4)

        result['region'] = self.get_region(location_text)

        # Normalize location name
        location_key = location_text.lower().strip()
        for name in self.STATIC_COORDS:
            if name in location_key or location_key in name:
                result['normalized_location'] = name.title()
                break

        if result['normalized_location'] is None:
            result['normalized_location'] = location_text.title()

        return result
