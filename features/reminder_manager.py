import json
import threading
import time
import re
from datetime import datetime, timedelta
from typing import Optional, List
from pathlib import Path
from config.settings import BASE_DIR

class Reminder:
    def __init__(self, reminder_id: int, user_id: str, message: str, trigger_time: datetime, 
                 recurring: bool = False, recurring_interval: Optional[timedelta] = None):
        self.id = reminder_id
        self.user_id = user_id
        self.message = message
        self.trigger_time = trigger_time
        self.created_at = datetime.now()
        self.completed = False
        self.recurring = recurring
        self.recurring_interval = recurring_interval
        self.active = True

class ReminderManager:
    def __init__(self):
        self.reminders_file = BASE_DIR / "data" / "reminders.json"
        self.reminders_file.parent.mkdir(exist_ok=True)
        self.reminders = self._load_reminders()
        self.active_timers = {}  # Track active timer threads
        self._start_existing_reminders()
        self.pending_reminders = {}  # Track reminders waiting for more info
    
    def _load_reminders(self) -> dict:
        """Load reminders from file"""
        if self.reminders_file.exists():
            try:
                with open(self.reminders_file, 'r') as f:
                    data = json.load(f)
                    # Convert string dates back to datetime objects
                    reminders = {}
                    for user_id, user_reminders in data.items():
                        reminders[user_id] = []
                        for reminder_data in user_reminders:
                            reminder = Reminder(
                                reminder_data['id'],
                                reminder_data['user_id'],
                                reminder_data['message'],
                                datetime.fromisoformat(reminder_data['trigger_time']),
                                reminder_data.get('recurring', False),
                                timedelta(seconds=reminder_data['recurring_interval']) if reminder_data.get('recurring_interval') else None
                            )
                            reminder.completed = reminder_data.get('completed', False)
                            reminder.active = reminder_data.get('active', True)
                            reminders[user_id].append(reminder)
                    return reminders
            except Exception as e:
                print(f"Error loading reminders: {e}")
                return {}
        return {}
    
    def _save_reminders(self):
        """Save reminders to file"""
        try:
            # Convert datetime objects to strings for JSON serialization
            data = {}
            for user_id, user_reminders in self.reminders.items():
                data[user_id] = []
                for reminder in user_reminders:
                    reminder_data = {
                        'id': reminder.id,
                        'user_id': reminder.user_id,
                        'message': reminder.message,
                        'trigger_time': reminder.trigger_time.isoformat(),
                        'created_at': reminder.created_at.isoformat(),
                        'completed': reminder.completed,
                        'active': reminder.active,
                        'recurring': reminder.recurring
                    }
                    if reminder.recurring_interval:
                        reminder_data['recurring_interval'] = reminder.recurring_interval.total_seconds()
                    data[user_id].append(reminder_data)
            
            with open(self.reminders_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving reminders: {e}")
    
    def handle_reminder_request(self, message: str, user_id: str, message_timestamp: str) -> str:
        """Handle reminder-related requests"""
        message_lower = message.lower()
        
        # Check for different types of reminder requests
        if any(phrase in message_lower for phrase in [
            "remind me to", 
            "reminder to", 
            "set reminder",
            "remind in"
        ]):
            return self.set_reminder(message, user_id, message_timestamp)
        
        elif any(phrase in message_lower for phrase in [
            "my reminders",
            "show reminders",
            "list reminders",
            "active reminders",
            "do i have any reminders",
            "any reminders"
        ]):
            return self.list_reminders(user_id)
        
        elif any(phrase in message_lower for phrase in [
            "cancel reminder",
            "delete reminder",
            "remove reminder"
        ]):
            return self.cancel_reminder(message, user_id)
        
        elif any(phrase in message_lower for phrase in [
            "edit reminder",
            "change reminder",
            "update reminder"
        ]):
            return self.edit_reminder(message, user_id)
        
        elif any(phrase in message_lower for phrase in [
            "clear all reminders",
            "delete all reminders"
        ]):
            return self.clear_all_reminders(user_id)
        
        else:
            # More conversational response
            return self.list_reminders(user_id) + "\n\nWant to set a new reminder? Just say 'Remind me to [task] in [time]'"
    
    def set_reminder(self, message: str, user_id: str, message_timestamp: str) -> str:
        """Set a new reminder with conversational follow-up"""
        try:
            # Parse the reminder request
            reminder_details = self._parse_reminder_request(message, message_timestamp)
            
            if not reminder_details:
                # Try to extract partial information
                task = self._extract_task(message)
                time_info = self._extract_time_info(message)
                
                if task and not time_info:
                    # Have task but no time - ask for time
                    self.pending_reminders[user_id] = {'task': task, 'step': 'waiting_for_time'}
                    return f"Got it! I'll remind you to '{task}'. When would you like me to remind you? (e.g., 'in 10 minutes', 'at 3pm')"
                elif not task and time_info:
                    # Have time but no task - ask for task
                    delay_seconds = self._parse_time_phrase(time_info)
                    self.pending_reminders[user_id] = {'time': time_info, 'delay_seconds': delay_seconds, 'step': 'waiting_for_task'}
                    return f"Got it! I'll set a reminder for {self._format_delay(delay_seconds)}. What would you like me to remind you about?"
                else:
                    # Neither found - ask for both
                    self.pending_reminders[user_id] = {'step': 'waiting_for_both'}
                    return "What would you like me to remind you about? And when should I remind you? (e.g., 'Remind me to call mom in 30 minutes')"
            
            task, delay_seconds, recurring = reminder_details
            
            # Check if we have pending information from previous conversation
            if user_id in self.pending_reminders:
                pending = self.pending_reminders[user_id]
                if 'task' in pending and not task:
                    task = pending['task']
                if 'time' in pending and not delay_seconds:
                    delay_seconds = pending.get('delay_seconds', 60)
                del self.pending_reminders[user_id]
            
            if not task:
                self.pending_reminders[user_id] = {'step': 'waiting_for_task'}
                return "What would you like me to remind you about?"
            
            if not delay_seconds:
                self.pending_reminders[user_id] = {'task': task, 'step': 'waiting_for_time'}
                return f"Got it! I'll remind you to '{task}'. When would you like me to remind you? (e.g., 'in 10 minutes')"
            
            # Calculate trigger time
            trigger_time = datetime.now() + timedelta(seconds=delay_seconds)
            
            # Create reminder
            if user_id not in self.reminders:
                self.reminders[user_id] = []
            
            reminder_id = len(self.reminders[user_id]) + 1
            recurring_interval = timedelta(seconds=delay_seconds) if recurring else None
            
            reminder = Reminder(
                reminder_id, user_id, task, trigger_time,
                recurring=recurring, recurring_interval=recurring_interval
            )
            
            self.reminders[user_id].append(reminder)
            self._save_reminders()
            
            # Start the timer
            self._start_reminder_timer(reminder)
            
            # Format the response (more conversational)
            time_str = self._format_delay(delay_seconds)
            if recurring:
                return f"✅ Perfect! I'll remind you to '{task}' every {time_str}."
            else:
                formatted_time = trigger_time.strftime("%I:%M %p").lstrip("0")
                return f"✅ Perfect! I'll remind you to '{task}' at {formatted_time}."
                
        except Exception as e:
            print(f"Error setting reminder: {e}")
            return "I'm having trouble setting that reminder. Try 'Remind me to [task] in [time]'"
    
    def _parse_reminder_request(self, message: str, message_timestamp: str) -> Optional[tuple]:
        """Parse reminder request to extract task and delay"""
        message_lower = message.lower()
        
        # Pattern: "Remind me to [task] in [time]"
        patterns = [
            r'remind me to (.+?) (?:in|after) (.+)',
            r'set reminder to (.+?) (?:in|after) (.+)',
            r'reminder to (.+?) (?:in|after) (.+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message_lower)
            if match:
                task = match.group(1).strip()
                time_phrase = match.group(2).strip()
                delay_seconds = self._parse_time_phrase(time_phrase)
                recurring = "every" in time_phrase or "recurring" in time_phrase
                return (task, delay_seconds, recurring)
        
        # Pattern: "Remind me in [time] to [task]"
        match = re.search(r'remind me (?:in|after) (.+?) to (.+)', message_lower)
        if match:
            time_phrase = match.group(1).strip()
            task = match.group(2).strip()
            delay_seconds = self._parse_time_phrase(time_phrase)
            recurring = "every" in time_phrase or "recurring" in time_phrase
            return (task, delay_seconds, recurring)
        
        # Try to extract just task or just time
        task = self._extract_task(message)
        time_info = self._extract_time_info(message)
        delay_seconds = self._parse_time_phrase(time_info) if time_info else 0
        
        return (task, delay_seconds if delay_seconds > 0 else None, False)
    
    def _extract_task(self, message: str) -> Optional[str]:
        """Extract task from message"""
        message_lower = message.lower()
        
        # Look for common patterns
        patterns = [
            r'remind me to (.+)',
            r'remind me (.+)',
            r'set reminder to (.+)',
            r'reminder to (.+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message_lower)
            if match:
                task = match.group(1).strip()
                # Remove time-related words
                task = re.sub(r'\s+(?:in|after|every|at)\s+.+$', '', task, flags=re.IGNORECASE).strip()
                if task:
                    return task
        
        return None
    
    def _extract_time_info(self, message: str) -> Optional[str]:
        """Extract time information from message"""
        message_lower = message.lower()
        
        # Look for time patterns
        patterns = [
            r'(?:in|after)\s+(.+)',
            r'at\s+(.+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message_lower)
            if match:
                time_phrase = match.group(1).strip()
                return time_phrase
        
        return None
    
    def _parse_time_phrase(self, time_phrase: str) -> int:
        """Parse time phrase to seconds"""
        if not time_phrase:
            return 0
            
        time_phrase = time_phrase.lower()
        
        # Handle common time expressions
        total_seconds = 0
        
        # Minutes
        minutes_match = re.search(r'(\d+)\s*(?:minute|min|mins)', time_phrase)
        if minutes_match:
            total_seconds += int(minutes_match.group(1)) * 60
        
        # Hours
        hours_match = re.search(r'(\d+)\s*(?:hour|hours|hr|hrs)', time_phrase)
        if hours_match:
            total_seconds += int(hours_match.group(1)) * 3600
        
        # Seconds
        seconds_match = re.search(r'(\d+)\s*(?:second|seconds|sec|secs)', time_phrase)
        if seconds_match:
            total_seconds += int(seconds_match.group(1))
        
        # Days
        days_match = re.search(r'(\d+)\s*(?:day|days)', time_phrase)
        if days_match:
            total_seconds += int(days_match.group(1)) * 86400
        
        # If no specific time found, default to 1 minute
        if total_seconds == 0 and time_phrase:
            total_seconds = 60
        
        return total_seconds
    
    def _format_delay(self, seconds: int) -> str:
        """Format seconds into human-readable time"""
        if seconds <= 0:
            return "a moment"
        elif seconds < 60:
            return f"{seconds} seconds"
        elif seconds < 3600:
            minutes = seconds // 60
            return f"{minutes} minute{'s' if minutes > 1 else ''}"
        elif seconds < 86400:
            hours = seconds // 3600
            return f"{hours} hour{'s' if hours > 1 else ''}"
        else:
            days = seconds // 86400
            return f"{days} day{'s' if days > 1 else ''}"
    
    def _start_reminder_timer(self, reminder: Reminder):
        """Start a timer for a reminder"""
        if reminder.id in self.active_timers:
            # Cancel existing timer
            self.active_timers[reminder.id].cancel()
        
        # Calculate delay
        delay = (reminder.trigger_time - datetime.now()).total_seconds()
        if delay > 0:
            timer = threading.Timer(delay, self._trigger_reminder, [reminder])
            timer.start()
            self.active_timers[reminder.id] = timer
    
    def _trigger_reminder(self, reminder: Reminder):
        """Trigger a reminder (this will be called by the timer)"""
        # This method will be called from a separate thread
        # Import send_message here to avoid circular import
        try:
            from integrations.imessage_interface import send_message
            message = f"⏰ Reminder: {reminder.message}"
            send_message(message, reminder.user_id)
            print(f"🔔 Sent reminder to {reminder.user_id}: {reminder.message}")
            
            # Handle recurring reminders
            if reminder.recurring and reminder.recurring_interval:
                # Update trigger time for next occurrence
                reminder.trigger_time = reminder.trigger_time + reminder.recurring_interval
                reminder.completed = False
                self._save_reminders()
                # Start timer for next occurrence
                self._start_reminder_timer(reminder)
            else:
                # Mark as completed
                reminder.completed = True
                self._save_reminders()
            
            # Remove from active timers
            if reminder.id in self.active_timers:
                del self.active_timers[reminder.id]
                
        except Exception as e:
            print(f"Error triggering reminder: {e}")
    
    def list_reminders(self, user_id: str) -> str:
        """List all active reminders for a user"""
        if user_id not in self.reminders or not self.reminders[user_id]:
            return "You don't have any reminders set at the moment! 😊 Want to set one? Just say 'Remind me to [task] in [time]'"
        
        active_reminders = [r for r in self.reminders[user_id] if r.active and not r.completed]
        
        if not active_reminders:
            return "No active reminders at the moment! 🎉 Want to set a new one? Just say 'Remind me to [task] in [time]'"
        
        reminder_list = ["📝 Here are your active reminders:"]
        for i, reminder in enumerate(sorted(active_reminders, key=lambda x: x.trigger_time), 1):
            time_str = reminder.trigger_time.strftime("%I:%M %p on %b %d").lstrip("0")
            recurring_str = " (🔁 recurring)" if reminder.recurring else ""
            reminder_list.append(f"{i}. {reminder.message} - {time_str}{recurring_str}")
        
        reminder_list.append("\nTo cancel a reminder, just say 'Cancel reminder [number]'")
        reminder_list.append("To edit a reminder, say 'Edit reminder [number]'")
        return "\n".join(reminder_list)
    
    def cancel_reminder(self, message: str, user_id: str) -> str:
        """Cancel a specific reminder by number or ID"""
        # Extract reminder number/ID
        id_match = re.search(r'(?:cancel|delete|remove) reminder\s*(\d+)', message.lower())
        if not id_match:
            # Try to get reminder by list number from "My reminders" list
            return "Please specify which reminder to cancel. You can say 'Cancel reminder [number]' after checking your reminder list."
        
        reminder_number = int(id_match.group(1))
        
        if user_id not in self.reminders:
            return "You don't have any reminders set!"
        
        # Get active reminders sorted by trigger time (same as list_reminders)
        active_reminders = [r for r in self.reminders[user_id] if r.active and not r.completed]
        active_reminders.sort(key=lambda x: x.trigger_time)
        
        if reminder_number <= 0 or reminder_number > len(active_reminders):
            return f"I couldn't find reminder number {reminder_number}. Check your reminder list with 'My reminders' to see the correct numbers."
        
        # Get the actual reminder by list position
        reminder_to_cancel = active_reminders[reminder_number - 1]  # 1-indexed to 0-indexed
        
        reminder_to_cancel.active = False
        # Cancel the timer if it exists
        if reminder_to_cancel.id in self.active_timers:
            self.active_timers[reminder_to_cancel.id].cancel()
            del self.active_timers[reminder_to_cancel.id]
        self._save_reminders()
        return f"✅ Got it! I've cancelled the reminder: '{reminder_to_cancel.message}'"
    
    def edit_reminder(self, message: str, user_id: str) -> str:
        """Edit an existing reminder"""
        # Extract reminder number
        id_match = re.search(r'(?:edit|change|update) reminder\s*(\d+)', message.lower())
        if not id_match:
            return "Please specify which reminder to edit. You can say 'Edit reminder [number]' after checking your reminder list."
        
        reminder_number = int(id_match.group(1))
        
        if user_id not in self.reminders:
            return "You don't have any reminders set!"
        
        # Get active reminders sorted by trigger time
        active_reminders = [r for r in self.reminders[user_id] if r.active and not r.completed]
        active_reminders.sort(key=lambda x: x.trigger_time)
        
        if reminder_number <= 0 or reminder_number > len(active_reminders):
            return f"I couldn't find reminder number {reminder_number}. Check your reminder list with 'My reminders' to see the correct numbers."
        
        # Get the actual reminder by list position
        reminder_to_edit = active_reminders[reminder_number - 1]
        
        # Store the reminder ID for editing and ask what to change
        self.pending_reminders[user_id] = {
            'editing_reminder_id': reminder_to_edit.id,
            'step': 'editing_reminder',
            'original_reminder': reminder_to_edit
        }
        
        return f"You want to edit: '{reminder_to_edit.message}' (due {reminder_to_edit.trigger_time.strftime('%I:%M %p').lstrip('0')}). What would you like to change? You can say 'Change the task' or 'Change the time'."
    
    def clear_all_reminders(self, user_id: str) -> str:
        """Clear all reminders for a user"""
        if user_id not in self.reminders or not self.reminders[user_id]:
            return "You don't have any reminders to clear!"
        
        # Cancel all active timers
        for reminder in self.reminders[user_id]:
            if reminder.id in self.active_timers:
                self.active_timers[reminder.id].cancel()
        
        self.active_timers.clear()
        self.reminders[user_id] = []
        self._save_reminders()
        
        return "✅ All your reminders have been cleared!"
    
    def _start_existing_reminders(self):
        """Start timers for existing reminders when the system starts"""
        current_time = datetime.now()
        
        for user_id, user_reminders in self.reminders.items():
            for reminder in user_reminders:
                if reminder.active and not reminder.completed:
                    if reminder.trigger_time > current_time:
                        # Future reminder - start timer
                        self._start_reminder_timer(reminder)
                    elif reminder.recurring and reminder.recurring_interval:
                        # Past recurring reminder - reschedule
                        while reminder.trigger_time <= current_time:
                            reminder.trigger_time += reminder.recurring_interval
                        self._start_reminder_timer(reminder)
                    else:
                        # Past non-recurring reminder - mark as completed
                        reminder.completed = True
                        self._save_reminders()
    def handle_reminder_followup(self, message, user_id, timestamp, reminder_data):
        """
        Handle follow-up messages during reminder setup (e.g., providing time).
        """
        print(f"  📝 Handling reminder follow-up for user {user_id}: {message}")
        # reminder_data should contain the initial reminder text
        reminder_text = reminder_data.get('text', 'something')
        
        # Try to parse the time from the follow-up message
        # Reuse or adapt the time parsing logic
        time_info = self._parse_reminder_time(message, timestamp)
        
        if time_info:
            trigger_time, is_recurring, interval = time_info
            # Create and save the reminder
            reminder_id = self._save_reminder(user_id, reminder_text, trigger_time, is_recurring, interval)
            
            # Schedule the reminder
            self._schedule_reminder(reminder_id, user_id, reminder_text, trigger_time, is_recurring, interval)
            
            if is_recurring:
                return f"✅ Recurring reminder set: '{reminder_text}' starting at {trigger_time.strftime('%-I:%M %p')} (ID: {reminder_id})"
            else:
                return f"✅ Reminder set: '{reminder_text}' for {trigger_time.strftime('%-I:%M %p')} (ID: {reminder_id})"
        else:
            # If time parsing fails, ask again or cancel
            return "Sorry, I couldn't understand the time. Please try again, like 'in 5 minutes' or 'at 3pm'."


# Global reminder manager instance
# Global reminder manager instance
reminder_manager = ReminderManager()

