#!/usr/bin/env python3
"""
Land Price Data Collection System
Main application interface for collecting and processing land price data
from Telegram channels and WhatsApp group exports.
"""

import asyncio
import argparse
import logging
import sys
from datetime import datetime
from typing import List, Dict, Any

from telegram_collector import TelegramDataCollector
from whatsapp_parser import WhatsAppParser
from data_processor import DataProcessor
from excel_exporter import ExcelExporter
from config import Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('land_price_collector.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class LandPriceCollector:
    def __init__(self):
        self.telegram_collector = TelegramDataCollector()
        self.whatsapp_parser = WhatsAppParser()
        self.data_processor = DataProcessor()
        self.excel_exporter = ExcelExporter()
    
    async def collect_telegram_data(self, channel_names: List[str] = None) -> List[Dict[str, Any]]:
        """Collect data from Telegram channels"""
        logger.info("Starting data collection from Telegram channels...")
        
        try:
            messages = await self.telegram_collector.collect_from_channels(channel_names)
            
            # Tag source
            for msg in messages:
                msg['source'] = 'telegram'
            
            logger.info(f"Collected {len(messages)} raw messages from Telegram")
            return messages
            
        except Exception as e:
            logger.error(f"Error collecting Telegram data: {e}")
            return []
    
    def collect_whatsapp_data(self, file_paths: List[str] = None) -> List[Dict[str, Any]]:
        """Collect data from WhatsApp exported chat files"""
        if not file_paths:
            file_paths = Config.WHATSAPP_CHAT_FILES
        
        if not file_paths:
            logger.info("No WhatsApp chat files specified. Skipping WhatsApp collection.")
            return []
        
        logger.info(f"Parsing {len(file_paths)} WhatsApp chat file(s)...")
        
        try:
            messages = self.whatsapp_parser.parse_multiple_files(file_paths)
            logger.info(f"Collected {len(messages)} raw messages from WhatsApp")
            return messages
            
        except Exception as e:
            logger.error(f"Error collecting WhatsApp data: {e}")
            return []
    
    def process_data(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process collected messages and generate dataset"""
        logger.info("Processing collected messages...")
        
        try:
            dataset = self.data_processor.get_final_dataset(messages)
            
            # Get statistics
            stats = self.data_processor.get_statistics(dataset)
            logger.info("Dataset Statistics:")
            for key, value in stats.items():
                if isinstance(value, (list, dict)):
                    logger.info(f"  {key}: {value}")
                else:
                    logger.info(f"  {key}: {value}")
            
            return dataset
            
        except Exception as e:
            logger.error(f"Error processing data: {e}")
            raise
    
    def export_dataset(self, dataset: List[Dict[str, Any]], output_file: str = None) -> str:
        """Export dataset to Excel"""
        logger.info("Exporting dataset to Excel...")
        
        try:
            if output_file is None:
                output_file = Config.OUTPUT_FILE
            
            exported_file = self.excel_exporter.export_to_excel(dataset, output_file)
            logger.info(f"Dataset exported to {exported_file}")
            return exported_file
            
        except Exception as e:
            logger.error(f"Error exporting dataset: {e}")
            raise
    
    async def run_collection(
        self,
        source: str = 'both',
        channel_names: List[str] = None,
        whatsapp_files: List[str] = None,
        output_file: str = None
    ):
        """Run the complete data collection pipeline"""
        start_time = datetime.now()
        logger.info(f"Starting land price data collection at {start_time}")
        logger.info(f"Data source: {source}")
        
        try:
            all_messages = []
            
            # Step 1: Collect data from selected source(s)
            if source in ('telegram', 'both'):
                telegram_messages = await self.collect_telegram_data(channel_names)
                all_messages.extend(telegram_messages)
            
            if source in ('whatsapp', 'both'):
                whatsapp_messages = self.collect_whatsapp_data(whatsapp_files)
                all_messages.extend(whatsapp_messages)
            
            if not all_messages:
                logger.warning("No messages collected from any source. Exiting.")
                return
            
            logger.info(f"Total raw messages collected: {len(all_messages)}")
            
            # Export raw data for debugging
            if all_messages:
                raw_file = self.excel_exporter.export_raw_data(all_messages)
                logger.info(f"Raw data exported to {raw_file}")
            
            # Step 2: Process data
            dataset = self.process_data(all_messages)
            
            if not dataset:
                logger.warning("No valid data after processing. Exiting.")
                return
            
            # Step 3: Export dataset
            exported_file = self.export_dataset(dataset, output_file)
            
            # Summary
            end_time = datetime.now()
            duration = end_time - start_time
            
            # Count by source
            telegram_count = sum(1 for d in dataset if d.get('source') == 'telegram')
            whatsapp_count = sum(1 for d in dataset if d.get('source') == 'whatsapp')
            
            logger.info("=" * 60)
            logger.info("COLLECTION SUMMARY")
            logger.info("=" * 60)
            logger.info(f"Start Time:          {start_time}")
            logger.info(f"End Time:            {end_time}")
            logger.info(f"Duration:            {duration}")
            logger.info(f"Raw Messages:        {len(all_messages)}")
            logger.info(f"Processed Listings:  {len(dataset)}")
            logger.info(f"  → From Telegram:   {telegram_count}")
            logger.info(f"  → From WhatsApp:   {whatsapp_count}")
            logger.info(f"Output File:         {exported_file}")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Error in collection pipeline: {e}")
            raise

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Land Price Data Collection System — Telegram & WhatsApp',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                                    # Collect from all Telegram channels
  python main.py --source telegram                  # Telegram only
  python main.py --source whatsapp --whatsapp chat.txt  # WhatsApp only
  python main.py --source both --whatsapp chat.txt  # Both sources
  python main.py --channels "Land Deals" "Property" # Specific Telegram channels
  python main.py --list-channels                    # List available Telegram channels
        """
    )
    parser.add_argument(
        '--source',
        choices=['telegram', 'whatsapp', 'both'],
        default='telegram',
        help='Data source to collect from (default: telegram)'
    )
    parser.add_argument(
        '--channels', 
        nargs='+', 
        help='List of Telegram channel names to collect from (default: all channels)'
    )
    parser.add_argument(
        '--whatsapp',
        nargs='+',
        help='WhatsApp exported chat .txt file path(s)'
    )
    parser.add_argument(
        '--output', 
        help='Output Excel file name (default: from config)'
    )
    parser.add_argument(
        '--list-channels', 
        action='store_true',
        help='List available Telegram channels and exit'
    )
    parser.add_argument(
        '--stats-only', 
        action='store_true',
        help='Only show statistics without exporting'
    )
    
    args = parser.parse_args()
    
    # Initialize collector
    collector = LandPriceCollector()
    
    async def run_async():
        if args.list_channels:
            # List available channels
            await collector.telegram_collector.connect()
            channels = await collector.telegram_collector.get_channels()
            print("\nAvailable Telegram Channels:")
            print("-" * 40)
            for i, channel in enumerate(channels, 1):
                print(f"{i}. {channel.title} (ID: {channel.id})")
            print("-" * 40)
            await collector.telegram_collector.client.disconnect()
            return
        
        # Determine source
        source = args.source
        if args.whatsapp and source == 'telegram':
            source = 'both'  # Auto-upgrade if WhatsApp files provided
        
        # Run collection
        await collector.run_collection(
            source=source,
            channel_names=args.channels,
            whatsapp_files=args.whatsapp,
            output_file=args.output
        )
    
    # Run async function
    asyncio.run(run_async())

if __name__ == "__main__":
    main()
