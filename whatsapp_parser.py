#!/usr/bin/env python3
"""
WhatsApp Chat Export Parser
Parses WhatsApp exported .txt chat files into structured message data
compatible with the Telegram collector output format.

Usage:
    Export chat from WhatsApp: Settings → Chat → Export Chat (Without Media)
    The exported .txt file can then be fed into this parser.
"""

import re
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class WhatsAppParser:
    """Parse WhatsApp exported chat .txt files into structured message data."""

    # Patterns for WhatsApp message timestamps
    # Format 1: MM/DD/YY, HH:MM AM/PM - Sender: Message
    # Format 2: DD/MM/YYYY, HH:MM - Sender: Message
    # Format 3: [DD/MM/YYYY, HH:MM:SS] Sender: Message
    TIMESTAMP_PATTERNS = [
        # 12-hour: 1/15/26, 3:45 PM - Sender: msg
        re.compile(
            r'^(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?\s*[APap][Mm])\s*-\s*(.+?):\s*(.+)$'
        ),
        # 24-hour: 15/01/2026, 15:45 - Sender: msg
        re.compile(
            r'^(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?)\s*-\s*(.+?):\s*(.+)$'
        ),
        # Bracketed: [15/01/2026, 15:45:30] Sender: msg
        re.compile(
            r'^\[(\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.+?):\s*(.+)$'
        ),
    ]

    # System messages to skip
    SYSTEM_PATTERNS = [
        re.compile(r'Messages and calls are end-to-end encrypted', re.IGNORECASE),
        re.compile(r'created group', re.IGNORECASE),
        re.compile(r'added you', re.IGNORECASE),
        re.compile(r'changed the subject', re.IGNORECASE),
        re.compile(r'changed this group', re.IGNORECASE),
        re.compile(r'changed the group', re.IGNORECASE),
        re.compile(r"You're now an admin", re.IGNORECASE),
        re.compile(r'left$', re.IGNORECASE),
        re.compile(r'joined using this group', re.IGNORECASE),
        re.compile(r'was removed', re.IGNORECASE),
    ]

    # Date parsing formats to try
    DATE_FORMATS = [
        '%m/%d/%y, %I:%M %p',      # US 12h: 1/15/26, 3:45 PM
        '%m/%d/%Y, %I:%M %p',      # US 12h full year
        '%d/%m/%y, %H:%M',          # EU 24h: 15/01/26, 15:45
        '%d/%m/%Y, %H:%M',          # EU 24h full year
        '%d/%m/%y, %I:%M %p',       # EU 12h
        '%d/%m/%Y, %I:%M %p',       # EU 12h full year
        '%m/%d/%y, %H:%M',          # US 24h
        '%m/%d/%Y, %H:%M',          # US 24h full year
        '%d/%m/%y, %H:%M:%S',       # With seconds
        '%d/%m/%Y, %H:%M:%S',       # With seconds full year
    ]

    def __init__(self):
        self.group_name = "WhatsApp Group"
        self.message_counter = 0

    def _is_system_message(self, text: str) -> bool:
        """Check if a message is a WhatsApp system message."""
        for pattern in self.SYSTEM_PATTERNS:
            if pattern.search(text):
                return True
        return False

    def _parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """Try multiple date formats to parse a WhatsApp timestamp."""
        cleaned = timestamp_str.strip().strip('[]')
        for fmt in self.DATE_FORMATS:
            try:
                return datetime.strptime(cleaned, fmt)
            except ValueError:
                continue
        logger.warning(f"Could not parse timestamp: {timestamp_str}")
        return None

    def _parse_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Try to parse a single line as a WhatsApp message."""
        for pattern in self.TIMESTAMP_PATTERNS:
            match = pattern.match(line)
            if match:
                timestamp_str, sender, text = match.groups()
                parsed_date = self._parse_timestamp(timestamp_str)

                if parsed_date and not self._is_system_message(text):
                    return {
                        'timestamp': parsed_date,
                        'sender': sender.strip(),
                        'text': text.strip(),
                    }
        return None

    def parse_file(self, file_path: str, group_name: str = None) -> List[Dict[str, Any]]:
        """
        Parse a WhatsApp exported chat .txt file.

        Args:
            file_path: Path to the exported .txt file
            group_name: Optional name for the group (defaults to filename)

        Returns:
            List of message dicts compatible with TelegramDataCollector output
        """
        path = Path(file_path)
        if not path.exists():
            logger.error(f"WhatsApp chat file not found: {file_path}")
            return []

        if group_name is None:
            # Use filename without extension as group name
            group_name = path.stem.replace('WhatsApp Chat with ', '').strip()

        self.group_name = group_name
        messages = []
        current_message = None

        try:
            # Try UTF-8 first, fall back to UTF-8 with BOM, then latin-1
            content = None
            for encoding in ['utf-8-sig', 'utf-8', 'latin-1']:
                try:
                    content = path.read_text(encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue

            if content is None:
                logger.error(f"Could not read file with any supported encoding: {file_path}")
                return []

            lines = content.splitlines()
            logger.info(f"Reading {len(lines)} lines from {file_path}")

            for line in lines:
                line = line.strip()
                if not line:
                    continue

                parsed = self._parse_line(line)

                if parsed:
                    # Save the previous message if it exists
                    if current_message:
                        messages.append(self._format_message(current_message))

                    current_message = parsed
                elif current_message:
                    # This is a continuation line (multiline message)
                    current_message['text'] += '\n' + line

            # Don't forget the last message
            if current_message:
                messages.append(self._format_message(current_message))

        except Exception as e:
            logger.error(f"Error parsing WhatsApp file {file_path}: {e}")

        # Filter out media-omitted and very short messages
        messages = [
            msg for msg in messages
            if msg['text']
            and '<Media omitted>' not in msg['text']
            and len(msg['text'].strip()) > 10
        ]

        logger.info(f"Parsed {len(messages)} valid messages from {file_path}")
        return messages

    def _format_message(self, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Format a parsed message to match Telegram collector output format."""
        self.message_counter += 1

        return {
            'id': f"wa_{self.message_counter}",
            'text': parsed['text'],
            'date': parsed['timestamp'],
            'channel': self.group_name,
            'channel_id': f"whatsapp_{self.group_name.lower().replace(' ', '_')}",
            'views': 0,  # WhatsApp doesn't have view counts
            'has_media': False,  # We parse "Without Media" exports
            'source': 'whatsapp',
            'sender': parsed['sender'],
        }

    def parse_multiple_files(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """Parse multiple WhatsApp chat export files."""
        all_messages = []

        for file_path in file_paths:
            logger.info(f"Parsing WhatsApp file: {file_path}")
            messages = self.parse_file(file_path)
            all_messages.extend(messages)
            logger.info(f"  → {len(messages)} messages from {file_path}")

        logger.info(f"Total WhatsApp messages parsed: {len(all_messages)}")
        return all_messages
