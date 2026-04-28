<<<<<<< HEAD
# Land Price Data Collection System

A comprehensive system for collecting, processing, and analyzing land price data from **Telegram channels** and **WhatsApp group exports** using NLP, multi-factor scoring, and geocoding.

## Features

- **Telegram API Integration**: Collect messages from multiple channels via Telethon
- **WhatsApp Chat Parsing**: Parse exported WhatsApp group `.txt` files
- **Advanced Text Processing**: Extract prices, locations, plot sizes, and amenities using regex (+ optional spaCy NLP)
- **Amenity Detection**: Identify 9 categories of proximity features (road access, title status, utilities, schools, hospitals, etc.)
- **Intelligent Scoring**: 5-factor weighted scoring (relevance, completeness, credibility, freshness, spam penalty)
- **Channel Reputation**: Configurable trust scores per channel/group via `channel_ratings.json`
- **Deduplication**: TF-IDF cosine similarity with repeated-post penalty
- **Geocoding**: 60+ Kenyan locations with Nominatim API fallback and local caching
- **Price Validation**: Filter unrealistic prices and compute price-per-sqm
- **Excel Export**: Multi-sheet reports (Dataset, Statistics, Location Analysis, Amenity Analysis, Metadata)

## Installation

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your Telegram API credentials
```

### Optional: NLP Enhancement
```bash
pip install spacy>=3.7.0
python -m spacy download en_core_web_sm
# Then set USE_NLP=true in .env
```

## Quick Start

```bash
# Telegram only (default)
python main.py

# Specific Telegram channels
python main.py --channels "Land Deals Kenya" "Property Kenya"

# WhatsApp only
python main.py --source whatsapp --whatsapp "chat_export.txt"

# Both sources combined
python main.py --source both --whatsapp "group1.txt" "group2.txt"

# List available Telegram channels
python main.py --list-channels
```

## Configuration

Edit `.env` or `config.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `TELEGRAM_API_ID` | — | From my.telegram.org |
| `TELEGRAM_API_HASH` | — | From my.telegram.org |
| `TELEGRAM_PHONE_NUMBER` | — | Your phone number |
| `WHATSAPP_CHAT_FILES` | — | Comma-separated .txt paths |
| `USE_NLP` | false | Enable spaCy NLP layer |
| `GEOCODING_ENABLED` | true | Enable Nominatim geocoding |
| `MIN_OVERALL_SCORE` | 0.6 | Minimum score threshold |
| `MAX_MESSAGES_PER_CHANNEL` | 1000 | Messages per channel |
| `MESSAGE_AGE_DAYS` | 30 | Max message age |

## Scoring Formula

```
score = 0.30 × relevance
      + 0.25 × completeness
      + 0.20 × credibility
      + 0.15 × freshness
      − 0.10 × spam_penalty
```

## Output Example

```json
{
  "price": 2500000,
  "size_sqm": 450,
  "location": "Kitengela",
  "lat": -1.4843,
  "lng": 36.9535,
  "overall_score": 0.87,
  "confidence_score": 0.81,
  "has_road_access": true,
  "has_title": true,
  "amenity_count": 4
}
```

## Project Structure

| File | Purpose |
|------|---------|
| `main.py` | CLI entry point and pipeline orchestration |
| `config.py` | Centralized configuration |
| `telegram_collector.py` | Telethon-based channel scraping |
| `whatsapp_parser.py` | WhatsApp .txt export parser |
| `text_preprocessor.py` | Text cleaning, price/size/location/amenity extraction |
| `scoring_system.py` | 5-factor scoring with channel reputation |
| `data_processor.py` | Dedup, validation, geocoding, confidence |
| `excel_exporter.py` | Multi-sheet styled Excel export |
| `geocoder.py` | GPS coordinates via static map + Nominatim API |
| `nlp_extractor.py` | Optional spaCy NLP enhancement |
| `channel_ratings.json` | Configurable channel trust scores |
=======
# DataMining-Tool
>>>>>>> fa49cad677d8495c50dc93b19eca98c3ed5f317c
