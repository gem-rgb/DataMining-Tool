import asyncio
from datetime import datetime, timedelta
from telethon import TelegramClient
from telethon.tl.types import Channel
import pandas as pd
from typing import List, Dict, Any
import logging
from config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TelegramDataCollector:
    def __init__(self):
        self.client = TelegramClient(
            'land_price_collector',
            Config.TELEGRAM_API_ID,
            Config.TELEGRAM_API_HASH
        )
        
    async def connect(self):
        """Connect to Telegram"""
        await self.client.start(phone=Config.TELEGRAM_PHONE_NUMBER)
        logger.info("Connected to Telegram successfully")
    
    async def get_channels(self) -> List[Channel]:
        """Get all channels the user is a member of"""
        channels = []
        async for dialog in self.client.iter_dialogs():
            if dialog.is_channel and not dialog.is_group:
                channels.append(dialog.entity)
        return channels
    
    async def get_messages_from_channel(self, channel: Channel, limit: int = None) -> List[Dict[str, Any]]:
        """Extract messages from a specific channel"""
        if limit is None:
            limit = Config.MAX_MESSAGES_PER_CHANNEL
            
        messages = []
        cutoff_date = datetime.now() - timedelta(days=Config.MESSAGE_AGE_DAYS)
        
        try:
            async for message in self.client.iter_messages(
                channel, 
                limit=limit,
                offset_date=cutoff_date
            ):
                if message.text and len(message.text.strip()) > 10:
                    messages.append({
                        'id': message.id,
                        'text': message.text,
                        'date': message.date,
                        'channel': channel.title,
                        'channel_id': channel.id,
                        'views': getattr(message, 'views', 0),
                        'has_media': bool(message.media)
                    })
        except Exception as e:
            logger.error(f"Error fetching messages from {channel.title}: {e}")
            
        return messages
    
    async def collect_from_channels(self, channel_names: List[str] = None) -> List[Dict[str, Any]]:
        """Collect messages from specified channels or all channels"""
        await self.connect()
        
        if channel_names:
            # Get specific channels by name
            all_channels = await self.get_channels()
            target_channels = [ch for ch in all_channels if ch.title in channel_names]
        else:
            # Get all channels
            target_channels = await self.get_channels()
        
        all_messages = []
        
        for channel in target_channels:
            logger.info(f"Collecting messages from: {channel.title}")
            messages = await self.get_messages_from_channel(channel)
            all_messages.extend(messages)
            logger.info(f"Collected {len(messages)} messages from {channel.title}")
        
        await self.client.disconnect()
        return all_messages
    
    def save_raw_data(self, messages: List[Dict[str, Any]], filename: str = 'raw_telegram_data.csv'):
        """Save raw messages to CSV"""
        df = pd.DataFrame(messages)
        df.to_csv(filename, index=False)
        logger.info(f"Raw data saved to {filename}")
        return df
