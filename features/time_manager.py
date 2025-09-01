from typing import Optional

class TimeManager:
    def __init__(self):
        pass
    
    def handle_time_query(self, message: str, message_timestamp: Optional[str] = None) -> str:
        """Handle time-only queries"""
        if message_timestamp and message_timestamp not in ['Unknown time', 'None']:
            try:
                # Extract time part and convert to 12-hour format
                time_part = message_timestamp.split(' ')[1]  # Get HH:MM:SS
                hour, minute, second = time_part.split(':')
                hour_int = int(hour)
                
                # Convert to 12-hour format
                if hour_int == 0:
                    display_time = f"12:{minute} AM"
                elif hour_int < 12:
                    display_time = f"{hour_int}:{minute} AM"
                elif hour_int == 12:
                    display_time = f"12:{minute} PM"
                else:
                    display_time = f"{hour_int-12}:{minute} PM"
                return f" The current time is {display_time}"
                
            except:
                return f"{message_timestamp}"
        else:
            return "🕐 I couldn't determine the exact time, but I'm here now!"
    
    def handle_date_query(self, message: str, message_timestamp: Optional[str] = None) -> str:
        """Handle date-only queries"""
        if message_timestamp and message_timestamp not in ['Unknown time', 'None']:
            try:
                # Get date part only
                date_part = message_timestamp.split(' ')[0]
                from datetime import datetime
                dt = datetime.strptime(date_part, "%Y-%m-%d")
                date_str = dt.strftime("%B %-d, %Y")
                return f"📅 Today's date is {date_str}"
            except:
                # Fallback - just show the date part
                try:
                    date_part = message_timestamp.split(' ')[0]
                    return f"📅 Today's date is {date_part}"
                except:
                    return f"📅 {message_timestamp}"
        else:
            return "📅 I couldn't determine today's date, but I'm here now!"
    
    def handle_day_query(self, message: str, message_timestamp: Optional[str] = None) -> str:
        """Handle day-only queries"""
        if message_timestamp and message_timestamp not in ['Unknown time', 'None']:
            try:
                # Get date part and determine day
                date_part = message_timestamp.split(' ')[0]
                from datetime import datetime
                dt = datetime.strptime(date_part, "%Y-%m-%d")
                day_str = dt.strftime("%A")
                return f"📅 Today is {day_str}"
            except:
                return f"📅 Based on your message timestamp: {message_timestamp}"
        else:
            return "📅 I couldn't determine what day it is, but I'm here now!"

# Global time manager instance
time_manager = TimeManager()

# Convenience functions for module-level access
def handle_time_query(message: str, message_timestamp: Optional[str] = None) -> str:
    return time_manager.handle_time_query(message, message_timestamp)

def handle_date_query(message: str, message_timestamp: Optional[str] = None) -> str:
    return time_manager.handle_date_query(message, message_timestamp)

def handle_day_query(message: str, message_timestamp: Optional[str] = None) -> str:
    return time_manager.handle_day_query(message, message_timestamp)