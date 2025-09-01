import re
import json
from datetime import datetime, timedelta
from dateutil import parser
from pathlib import Path
from config.settings import BASE_DIR

class CalendarManager:
    def __init__(self):
        self.events_file = BASE_DIR / "data" / "events.json"
        self.events_file.parent.mkdir(exist_ok=True)
        self.events = self._load_events()
    
    def _load_events(self):
        """Load events from file"""
        if self.events_file.exists():
            try:
                with open(self.events_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_events(self):
        """Save events to file"""
        try:
            with open(self.events_file, 'w') as f:
                json.dump(self.events, f, indent=2, default=str)
        except Exception as e:
            print(f"Error saving events: {e}")
    
    def handle_calendar_request(self, message, user_id):
        """Handle calendar-related requests"""
        
        message_lower = message.lower()
        
        # Check for viewing calendar requests
        if any(phrase in message_lower for phrase in [
            "what's on my calendar", 
            "my schedule", 
            "my events", 
            "calendar events",
            "upcoming events"
        ]):
            return self.get_upcoming_events(user_id)
        
        # Check for scheduling requests
        elif any(phrase in message_lower for phrase in [
            "schedule", 
            "meeting", 
            "appointment", 
            "book", 
            "plan"
        ]):
            return self.schedule_event_from_message(message, user_id)
        
        # Check for cancellation requests
        elif any(phrase in message_lower for phrase in [
            "cancel event", 
            "delete event", 
            "remove event"
        ]):
            return self.cancel_event_from_message(message, user_id)
        
        else:
            return "I can help with calendar management! Try saying 'Schedule [event] for [date/time]' or 'What's on my calendar?'"
    
    def schedule_event_from_message(self, message, user_id):
        """Extract and schedule event from message"""
        # Extract event details
        event_title = self.extract_event_title(message)
        event_datetime = self.extract_event_datetime(message)
        
        if not event_title:
            return "I couldn't understand what event to schedule. Try 'Schedule [event] for [date/time]'"
        
        return self.schedule_event(user_id, event_title, event_datetime)
    
    def schedule_event(self, user_id, title, event_datetime=None):
        """Schedule a new event"""
        # Initialize user events if not exists
        if user_id not in self.events:
            self.events[user_id] = []
        
        # Create event
        event = {
            "id": len(self.events[user_id]) + 1,
            "title": title,
            "datetime": event_datetime.isoformat() if event_datetime else datetime.now().isoformat(),
            "created_at": datetime.now().isoformat(),
            "cancelled": False
        }
        
        self.events[user_id].append(event)
        self._save_events()
        
        time_text = event_datetime.strftime("%Y-%m-%d %H:%M") if event_datetime else "TBD"
        return f"📅 Event scheduled: '{title}' for {time_text} (ID: {event['id']})"
    
    def get_upcoming_events(self, user_id, days=7):
        """Get upcoming events"""
        if user_id not in self.events or not self.events[user_id]:
            return "Your calendar is empty! 📅 Try saying 'Schedule [event] for [date/time]' to add events."
        
        # Filter out cancelled events and get upcoming ones
        upcoming_events = []
        now = datetime.now()
        future_limit = now + timedelta(days=days)
        
        for event in self.events[user_id]:
            if not event.get('cancelled', False):
                try:
                    event_time = datetime.fromisoformat(event['datetime'])
                    if now <= event_time <= future_limit:
                        upcoming_events.append((event_time, event))
                except:
                    # Handle old format or invalid dates
                    upcoming_events.append((now, event))
        
        # Sort by date
        upcoming_events.sort(key=lambda x: x[0])
        
        if not upcoming_events:
            return f"No events scheduled in the next {days} days! 🎉"
        
        event_list = [f"📅 Your upcoming events (next {days} days):"]
        for event_time, event in upcoming_events[:10]:  # Show max 10 events
            time_str = event_time.strftime("%m/%d %H:%M") if event_time else "TBD"
            event_list.append(f"• {event['title']} - {time_str} (ID: {event['id']})")
        
        return "\n".join(event_list)
    
    def cancel_event_from_message(self, message, user_id):
        """Cancel an event based on message"""
        id_match = re.search(r'(?:cancel|delete|remove) event\s*(\d+)', message, re.IGNORECASE)
        if id_match:
            event_id = int(id_match.group(1))
            return self.cancel_event(user_id, event_id)
        else:
            return "Please specify which event to cancel. Try 'Cancel event [ID]'"
    
    def cancel_event(self, user_id, event_id):
        """Cancel an event"""
        if user_id not in self.events:
            return "No events found for you."
        
        for event in self.events[user_id]:
            if event['id'] == event_id:
                if event.get('cancelled', False):
                    return f"Event {event_id} is already cancelled!"
                
                event['cancelled'] = True
                self._save_events()
                return f"❌ Event '{event['title']}' (ID: {event_id}) has been cancelled."
        
        return f"Event with ID {event_id} not found."
    
    def extract_event_title(self, message):
        """Extract event title from message"""
        message_lower = message.lower()
        
        # Handle specific patterns
        patterns = [
            r'(?:schedule|set up|create|add)\s+(.+?)(?:\s+(?:for|on|at)\s+.+)?$',
            r'(?:meeting|appointment)\s+(.+?)(?:\s+(?:for|on|at)\s+.+)?$',
            r'(?:book|plan)\s+(.+?)(?:\s+(?:for|on|at)\s+.+)?$'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                title = match.group(1).strip()
                # Remove common trailing words
                title = re.sub(r'\s+(for|on|at|by|with)\s*$', '', title, flags=re.IGNORECASE)
                if title:
                    return title
        
        # If no pattern matches, try to extract the main subject
        if "meeting" in message_lower:
            return "meeting"
        elif "appointment" in message_lower:
            return "appointment"
        elif "call" in message_lower:
            return "call"
        elif "lunch" in message_lower:
            return "lunch"
        elif "dinner" in message_lower:
            return "dinner"
        
        # Fallback - return the whole message as title (without time references)
        title = re.sub(r'\s+(for|on|at|by|with)\s+(tomorrow|today|\d+:\d+|\d+/\d+).*$', '', message, flags=re.IGNORECASE)
        return title.strip() or "event"
    
    def extract_event_datetime(self, message):
        """Extract event datetime from message"""
        try:
            # Try to parse the datetime using dateutil
            parsed_datetime = parser.parse(message, fuzzy=True)
            return parsed_datetime
        except Exception as e:
            # Default to tomorrow at 10am if parsing fails
            tomorrow = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
            return tomorrow

# Global calendar manager instance
calendar_manager = CalendarManager()

# Convenience function for module-level access
def handle_calendar_request(message, user_id):
    return calendar_manager.handle_calendar_request(message, user_id)