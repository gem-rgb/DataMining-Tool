import pandas as pd
from typing import List, Dict, Any
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ExcelExporter:
    def __init__(self):
        self.workbook = None
        self.writer = None
    
    def create_dataset_sheet(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """Create main dataset sheet"""
        # Select relevant columns for the dataset
        columns = [
            'id', 'date', 'channel', 'source', 'price', 'size_sqm', 'location',
            'normalized_location', 'lat', 'lng', 'region', 'price_per_sqm',
            'overall_score', 'confidence_score', 'relevance_score',
            'completeness_score', 'credibility_score', 'freshness_score',
            'spam_penalty',
            # Amenity columns
            'has_road_access', 'has_title', 'has_water', 'has_electricity',
            'has_security', 'near_school', 'near_hospital', 'near_shopping',
            'near_transport', 'amenity_count', 'amenity_keywords',
            # Metadata
            'has_media', 'views', 'post_frequency'
        ]
        
        # Create DataFrame
        df = pd.DataFrame(data)
        
        # Select only available columns
        available_columns = [col for col in columns if col in df.columns]
        df = df[available_columns]
        
        # Sort by overall score (descending)
        if 'overall_score' in df.columns:
            df = df.sort_values('overall_score', ascending=False)
        
        # Format date column
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        
        # Round numeric columns
        numeric_columns = ['price', 'size_sqm', 'price_per_sqm', 'lat', 'lng',
                          'overall_score', 'confidence_score', 'relevance_score',
                          'completeness_score', 'credibility_score', 'freshness_score',
                          'spam_penalty']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').round(4)
        
        # Convert amenity_keywords list to string
        if 'amenity_keywords' in df.columns:
            df['amenity_keywords'] = df['amenity_keywords'].apply(
                lambda x: ', '.join(x) if isinstance(x, list) else str(x) if x else ''
            )
        
        return df
    
    def create_statistics_sheet(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """Create statistics summary sheet"""
        if not data:
            return pd.DataFrame()
        
        # Calculate statistics
        prices = [item.get('price') for item in data if item.get('price')]
        sizes = [item.get('size_sqm') for item in data if item.get('size_sqm')]
        scores = [item.get('overall_score') for item in data if item.get('overall_score')]
        
        locations = list(set([item.get('location') for item in data if item.get('location')]))
        channels = list(set([item.get('channel') for item in data if item.get('channel')]))
        
        # Source counts
        telegram_count = sum(1 for item in data if item.get('source') == 'telegram')
        whatsapp_count = sum(1 for item in data if item.get('source') == 'whatsapp')
        
        stats_data = [
            ['Dataset Overview', ''],
            ['Total Listings', len(data)],
            ['From Telegram', telegram_count],
            ['From WhatsApp', whatsapp_count],
            ['Listings with Price', len(prices)],
            ['Listings with Size', len(sizes)],
            ['Unique Locations', len(locations)],
            ['Unique Channels/Groups', len(channels)],
            ['', ''],
            ['Price Statistics (KES)', ''],
            ['Average Price', f"{sum(prices)/len(prices):,.0f}" if prices else 'N/A'],
            ['Median Price', f"{sorted(prices)[len(prices)//2]:,.0f}" if prices else 'N/A'],
            ['Min Price', f"{min(prices):,.0f}" if prices else 'N/A'],
            ['Max Price', f"{max(prices):,.0f}" if prices else 'N/A'],
            ['', ''],
            ['Size Statistics (sqm)', ''],
            ['Average Size', f"{sum(sizes)/len(sizes):,.0f}" if sizes else 'N/A'],
            ['Median Size', f"{sorted(sizes)[len(sizes)//2]:,.0f}" if sizes else 'N/A'],
            ['Min Size', f"{min(sizes):,.0f}" if sizes else 'N/A'],
            ['Max Size', f"{max(sizes):,.0f}" if sizes else 'N/A'],
            ['', ''],
            ['Quality Scores', ''],
            ['Average Overall Score', f"{sum(scores)/len(scores):.3f}" if scores else 'N/A'],
            ['Median Overall Score', f"{sorted(scores)[len(scores)//2]:.3f}" if scores else 'N/A'],
            ['High Quality Listings (score > 0.8)', len([s for s in scores if s > 0.8])],
            ['Medium Quality Listings (score 0.5-0.8)', len([s for s in scores if 0.5 <= s <= 0.8])],
            ['Low Quality Listings (score < 0.5)', len([s for s in scores if s < 0.5])],
            ['', ''],
            ['Amenity Coverage', ''],
            ['Listings with Road Access', sum(1 for item in data if item.get('has_road_access'))],
            ['Listings with Title Deed', sum(1 for item in data if item.get('has_title'))],
            ['Listings with Water', sum(1 for item in data if item.get('has_water'))],
            ['Listings with Electricity', sum(1 for item in data if item.get('has_electricity'))],
            ['Listings with Security', sum(1 for item in data if item.get('has_security'))],
            ['Listings near School', sum(1 for item in data if item.get('near_school'))],
            ['Listings near Hospital', sum(1 for item in data if item.get('near_hospital'))],
            ['Listings near Shopping', sum(1 for item in data if item.get('near_shopping'))],
            ['Listings near Transport', sum(1 for item in data if item.get('near_transport'))],
        ]
        
        return pd.DataFrame(stats_data, columns=['Metric', 'Value'])
    
    def create_location_analysis_sheet(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """Create location-based analysis sheet"""
        location_data = {}
        
        for item in data:
            location = item.get('normalized_location') or item.get('location', 'Unknown')
            price = item.get('price')
            size = item.get('size_sqm')
            score = item.get('overall_score', 0)
            
            if location not in location_data:
                location_data[location] = {
                    'listings': 0,
                    'total_price': 0,
                    'prices': [],
                    'sizes': [],
                    'scores': [],
                    'region': item.get('region', 'Unknown'),
                    'lat': item.get('lat'),
                    'lng': item.get('lng'),
                    'amenity_counts': [],
                }
            
            location_data[location]['listings'] += 1
            location_data[location]['scores'].append(score)
            location_data[location]['amenity_counts'].append(item.get('amenity_count', 0))
            
            if price:
                location_data[location]['total_price'] += price
                location_data[location]['prices'].append(price)
            
            if size:
                location_data[location]['sizes'].append(size)
        
        # Create summary DataFrame
        analysis_data = []
        for location, stats in location_data.items():
            avg_price = stats['total_price'] / len(stats['prices']) if stats['prices'] else 0
            avg_size = sum(stats['sizes']) / len(stats['sizes']) if stats['sizes'] else 0
            avg_score = sum(stats['scores']) / len(stats['scores']) if stats['scores'] else 0
            avg_amenities = sum(stats['amenity_counts']) / len(stats['amenity_counts']) if stats['amenity_counts'] else 0
            
            analysis_data.append({
                'Location': location,
                'Region': stats['region'],
                'Lat': stats['lat'],
                'Lng': stats['lng'],
                'Listings': stats['listings'],
                'Average Price (KES)': round(avg_price, 0),
                'Median Price (KES)': sorted(stats['prices'])[len(stats['prices'])//2] if stats['prices'] else 0,
                'Average Size (sqm)': round(avg_size, 1),
                'Price per sqm (KES)': round(avg_price / avg_size, 0) if avg_size > 0 else 0,
                'Average Score': round(avg_score, 3),
                'Avg Amenity Count': round(avg_amenities, 1),
            })
        
        df = pd.DataFrame(analysis_data)
        if not df.empty:
            df = df.sort_values('Listings', ascending=False)
        
        return df
    
    def create_amenity_analysis_sheet(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """Create amenity-based analysis sheet — shows how amenities affect price."""
        if not data:
            return pd.DataFrame()
        
        amenity_fields = [
            ('has_road_access', 'Road Access'),
            ('has_title', 'Title Deed'),
            ('has_water', 'Water'),
            ('has_electricity', 'Electricity'),
            ('has_security', 'Security'),
            ('near_school', 'Near School'),
            ('near_hospital', 'Near Hospital'),
            ('near_shopping', 'Near Shopping'),
            ('near_transport', 'Near Transport'),
        ]
        
        analysis_rows = []
        
        for field, label in amenity_fields:
            with_amenity = [item for item in data if item.get(field)]
            without_amenity = [item for item in data if not item.get(field)]
            
            prices_with = [item.get('price') for item in with_amenity if item.get('price')]
            prices_without = [item.get('price') for item in without_amenity if item.get('price')]
            
            avg_with = sum(prices_with) / len(prices_with) if prices_with else 0
            avg_without = sum(prices_without) / len(prices_without) if prices_without else 0
            
            # Price premium percentage
            premium = ((avg_with - avg_without) / avg_without * 100) if avg_without > 0 else 0
            
            analysis_rows.append({
                'Amenity': label,
                'Listings With': len(with_amenity),
                'Listings Without': len(without_amenity),
                'Coverage %': f"{len(with_amenity) / len(data) * 100:.1f}%" if data else '0%',
                'Avg Price With (KES)': f"{avg_with:,.0f}" if avg_with else 'N/A',
                'Avg Price Without (KES)': f"{avg_without:,.0f}" if avg_without else 'N/A',
                'Price Premium %': f"{premium:+.1f}%" if avg_without > 0 else 'N/A',
            })
        
        return pd.DataFrame(analysis_rows)
    
    def style_workbook(self, file_path: str):
        """Apply styling to the Excel workbook"""
        try:
            wb = openpyxl.load_workbook(file_path)
            
            # Define styles
            header_font = Font(bold=True, color='FFFFFF')
            header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
            header_alignment = Alignment(horizontal='center', vertical='center')
            border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            
            # Conditional color fills for scores
            high_score_fill = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
            medium_score_fill = PatternFill(start_color='FFEB9C', end_color='FFEB9C', fill_type='solid')
            low_score_fill = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
            
            # Style each sheet
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                
                # Style headers
                for cell in ws[1]:
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_alignment
                    cell.border = border
                
                # Style data cells
                for row in ws.iter_rows(min_row=2):
                    for cell in row:
                        cell.border = border
                
                # Apply conditional coloring to score columns in Dataset sheet
                if sheet_name == 'Dataset':
                    # Find the overall_score column index
                    score_col = None
                    for idx, cell in enumerate(ws[1], 1):
                        if cell.value == 'overall_score':
                            score_col = idx
                            break
                    
                    if score_col:
                        for row in ws.iter_rows(min_row=2, min_col=score_col, max_col=score_col):
                            for cell in row:
                                try:
                                    val = float(cell.value) if cell.value else 0
                                    if val >= 0.8:
                                        cell.fill = high_score_fill
                                    elif val >= 0.5:
                                        cell.fill = medium_score_fill
                                    elif val > 0:
                                        cell.fill = low_score_fill
                                except (ValueError, TypeError):
                                    pass
                
                # Auto-adjust column widths
                for column in ws.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column_letter].width = adjusted_width
                
                # Freeze top row
                ws.freeze_panes = ws['A2']
            
            # Save styled workbook
            wb.save(file_path)
            logger.info(f"Applied styling to {file_path}")
            
        except Exception as e:
            logger.error(f"Error styling workbook: {e}")
    
    def export_to_excel(self, data: List[Dict[str, Any]], file_path: str = None) -> str:
        """Export data to Excel with multiple sheets"""
        if file_path is None:
            file_path = f"land_prices_dataset_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        try:
            # Create DataFrames
            dataset_df = self.create_dataset_sheet(data)
            stats_df = self.create_statistics_sheet(data)
            location_df = self.create_location_analysis_sheet(data)
            amenity_df = self.create_amenity_analysis_sheet(data)
            
            # Create Excel writer
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                # Write datasets
                dataset_df.to_excel(writer, sheet_name='Dataset', index=False)
                stats_df.to_excel(writer, sheet_name='Statistics', index=False)
                location_df.to_excel(writer, sheet_name='Location Analysis', index=False)
                amenity_df.to_excel(writer, sheet_name='Amenity Analysis', index=False)
                
                # Add metadata sheet
                metadata = {
                    'Metric': [
                        'Export Date',
                        'Total Records',
                        'Data Sources',
                        'Telegram Records',
                        'WhatsApp Records',
                        'Geocoding Enabled',
                        'NLP Enabled',
                        'Processing Version'
                    ],
                    'Value': [
                        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        len(data),
                        ', '.join(set(item.get('source', 'telegram') for item in data)),
                        sum(1 for item in data if item.get('source') == 'telegram'),
                        sum(1 for item in data if item.get('source') == 'whatsapp'),
                        str(Config.GEOCODING_ENABLED),
                        str(Config.USE_NLP),
                        '2.0'
                    ]
                }
                metadata_df = pd.DataFrame(metadata)
                metadata_df.to_excel(writer, sheet_name='Metadata', index=False)
            
            # Apply styling
            self.style_workbook(file_path)
            
            logger.info(f"Successfully exported {len(data)} records to {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Error exporting to Excel: {e}")
            raise
    
    def export_raw_data(self, messages: List[Dict[str, Any]], file_path: str = None) -> str:
        """Export raw messages for debugging"""
        if file_path is None:
            file_path = f"raw_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        try:
            df = pd.DataFrame(messages)
            df.to_csv(file_path, index=False)
            logger.info(f"Raw data exported to {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Error exporting raw data: {e}")
            raise
