import re
from datetime import datetime
import pytz
import timedelta

def is_valid_phone_number(phone):
    """Check if phone number is valid"""
    pattern = r'^\+?1?[2-9]\d{2}[2-9]\d{2}\d{4}$'
    return bool(re.match(pattern, phone.replace('-', '').replace(' ', '').replace('(', '').replace(')', '')))

def extract_phone_number(text):
    """Extract phone number from text"""
    patterns = [
        r'\+?1?[2-9]\d{2}[2-9]\d{2}\d{4}',
        r'\(\d{3}\)\s*\d{3}-\d{4}',
        r'\d{3}-\d{3}-\d{4}'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group()
    return None

def parse_date_time(text):
    """Parse date and time from text"""
    # This is a simplified version - you'd want to use more robust parsing
    from dateutil import parser
    try:
        return parser.parse(text, fuzzy=True)
    except:
        return None

def format_phone_number(phone):
    """Format phone number for consistent storage"""
    # Remove all non-digit characters
    digits = re.sub(r'\D', '', phone)
    
    # Handle US numbers
    if len(digits) == 10:
        return f"+1{digits}"
    elif len(digits) == 11 and digits[0] == '1':
        return f"+{digits}"
    else:
        return phone

def apple_timestamp_to_human(timestamp):
    """Convert Apple timestamp to human readable format"""
    # Apple timestamps start from 2001-01-01
    mac_epoch = datetime(2001, 1, 1)
    human_date = mac_epoch + timedelta(seconds=timestamp/1000000000)
    return human_date.strftime("%Y-%m-%d %H:%M:%S")

def get_current_time_formatted():
    """Get current time in a readable format"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")