# core/message_handler.py
import re  # <-- Added for regex parsing in draft message
import json
import time
import datetime
from pathlib import Path
from core.assistant import assistant
from features.time_manager import handle_date_query, handle_day_query, handle_time_query
from features import task_manager, web_search, analytics, time_manager, reminder_manager
from features.intent_classifier import intent_classifier
from utils.helpers import is_valid_phone_number
from core.context_manager import context_manager
from features.hotel_booking import handle_booking_request
from config.settings import ACTIVATION_KEYWORD, ALLOWED_USERS_FILE, BASE_DIR
# <-- Added import for iMessageInterface to access get_buddy_list -->
# from integrations.imessage_interface import imessage_interface

class MessageHandler:
    def __init__(self):
        self.assistant = assistant
        self.intent_classifier = intent_classifier
        self.allowed_users_file = ALLOWED_USERS_FILE
        self.allowed_users_file.parent.mkdir(exist_ok=True)
        self.allowed_users = self._load_allowed_users()
        self.pending_notifications = {}  # Track pending search notifications

    def _load_allowed_users(self):
        """Load allowed users from file"""
        if self.allowed_users_file.exists():
            try:
                with open(self.allowed_users_file, 'r') as f:
                    return set(json.load(f))
            except:
                return set()
        return set()

    def _save_allowed_users(self):
        """Save allowed users to file"""
        try:
            with open(self.allowed_users_file, 'w') as f:
                json.dump(list(self.allowed_users), f, indent=2)
        except:
            pass  # Fail silently

    def _is_user_allowed(self, user_id):
        """Check if user is in allowed list"""
        return user_id in self.allowed_users

    def _add_allowed_user(self, user_id):
        """Add user to allowed list"""
        self.allowed_users.add(user_id)
        self._save_allowed_users()

    def _is_activation_request(self, message):
        """Check if message is an activation request"""
        return message.lower().strip().startswith(ACTIVATION_KEYWORD.lower())

    # core/message_handler.py (Inside the MessageHandler class)

    def _handle_draft_message_request(self, message, sender):
        """
        Handle requests to draft and send messages.
        Robust parsing logic for common formats.
        """
        message_original = message.strip()  # Keep original case for message content
        message_lower = message_original.lower()

        # --- Robust Parsing Logic ---
        recipient_name = None
        message_content = None

        # --- Pattern 1: Send "content" to Name (Handles double quotes)
        # This pattern is specifically for the failing case: Send "hey baby" to Sakshi
        # It's more specific and should work better.
        send_double_match = re.search(r'^send\s+"([^"]+)"\s+to\s+(\S+)', message_lower)
        if send_double_match:
            message_content = send_double_match.group(1).strip()
            recipient_name = send_double_match.group(2).strip()
            # Remove common trailing punctuation from the recipient name
            recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
        else:
            # --- Pattern 2: Send 'content' to Name (Handles single quotes)
            send_single_match = re.search(r"^send\s+'([^']+)' to\s+(\S+)", message_lower)
            if send_single_match:
                message_content = send_single_match.group(1).strip()
                recipient_name = send_single_match.group(2).strip()
                recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
            else:
                # --- Pattern 3: Send content to Name (No quotes, risky but sometimes works)
                # This is harder because it's ambiguous where content ends and name starts.
                # Let's try a simple heuristic: content is everything after 'send' up to ' to '
                send_no_quote_match = re.search(r"^send\s+(.+?)\s+to\s+(\S+)", message_lower)
                if send_no_quote_match:
                    # This is very fragile. Let's only use it if the content seems reasonable (no trailing punctuation)
                    temp_content = send_no_quote_match.group(1).strip()
                    temp_recipient = send_no_quote_match.group(2).strip()
                    temp_recipient_clean = re.sub(r'[.,;!?]+$', '', temp_recipient)
                    # Basic check: content shouldn't end with punctuation if unquoted
                    if not re.search(r'[.!?]$', temp_content):
                        message_content = temp_content
                        recipient_name = temp_recipient_clean
                # --- Pattern 4: Text Name "content"
                if not (recipient_name and message_content):
                    text_double_match = re.search(r'^text\s+(\S+)\s+"([^"]+)"', message_lower)
                    if text_double_match:
                        recipient_name = text_double_match.group(1).strip()
                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
                        message_content = text_double_match.group(2).strip()
                # --- Pattern 5: Text Name 'content'
                if not (recipient_name and message_content):
                    text_single_match = re.search(r"^text\s+(\S+)\s+'([^']+)'", message_lower)
                    if text_single_match:
                        recipient_name = text_single_match.group(1).strip()
                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
                        message_content = text_single_match.group(2).strip()
                # --- Pattern 6: Message Name "content"
                if not (recipient_name and message_content):
                    msg_double_match = re.search(r'^message\s+(\S+)\s+"([^"]+)"', message_lower)
                    if msg_double_match:
                        recipient_name = msg_double_match.group(1).strip()
                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
                        message_content = msg_double_match.group(2).strip()
                # --- Pattern 7: Message Name 'content'
                if not (recipient_name and message_content):
                    msg_single_match = re.search(r"^message\s+(\S+)\s+'([^']+)'", message_lower)
                    if msg_single_match:
                        recipient_name = msg_single_match.group(1).strip()
                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)
                        message_content = msg_single_match.group(2).strip()

        # --- End Robust Parsing ---

        # Final cleanup
        if recipient_name:
            recipient_name = recipient_name.strip()
        if message_content:
            message_content = message_content.strip()

        print(f"  📬 Parsed Draft Message: To '{recipient_name}', Content: '{message_content}'") # Debug log

        if not recipient_name or not message_content:
            return ("I'm not sure who to send the message to or what the message should say. "
                    "Please try 'Send \"Hello\" to John' or 'Text Jane \"Meeting at 3pm\"'.")

        # --- Get Buddy List ---
        # Move the import inside the function to avoid circular imports at module level
        from integrations.imessage_interface import imessage_interface

        print(f"  📬 Draft Message Request: To '{recipient_name}', Content: '{message_content}'")
        buddy_names = imessage_interface.get_buddy_list()
        if not buddy_names:
            return "❌ Sorry, I couldn't retrieve your contact list. Make sure you have contacts in Messages."

        print(f"  👥 Available buddies: {buddy_names}")

        # --- Simple Name Matching ---
        matched_buddy = None
        potential_matches = []
        for name in buddy_names:
            if recipient_name.lower() == name.lower():
                matched_buddy = name
                break
            elif recipient_name.lower() in name.lower():
                potential_matches.append(name)

        if not matched_buddy:
            if len(potential_matches) == 1:
                matched_buddy = potential_matches[0]
                print(f"  ⚠️ Using potential match: '{matched_buddy}' for '{recipient_name}'")
            elif len(potential_matches) > 1:
                return (f"I found multiple contacts matching '{recipient_name}': "
                        f"{', '.join(potential_matches)}. Please be more specific.")
            else:
                return f"Sorry, I couldn't find a contact named '{recipient_name}' in your iMessage buddy list."

        if matched_buddy:
            # --- Send the Message ---
            # Use the original case for the message content if possible, or the parsed lower case is fine
            # since the user typed it that way.
            success = imessage_interface.send_message(message_content, matched_buddy)
            if success:
                return f"✅ I've sent your message to {matched_buddy}."
            else:
                return f"❌ Sorry, I couldn't send the message to {matched_buddy}. There was an error."

        return f"Sorry, I couldn't identify the recipient '{recipient_name}'."

    def process_incoming_message(self, message, sender, timestamp):
        """Process incoming iMessage and generate appropriate response"""
        
        # Check for activation keyword
        if self._is_activation_request(message):
            self._add_allowed_user(sender)
            return f"Hey there! 🌟 I'm SAM, your digital best friend. I've been activated for you now! Feel free to chat with me anytime. What's on your mind today?"
        
        # Check if user is allowed
        if not self._is_user_allowed(sender):
            return None  # Don't respond to unauthorized users

        # --- CHECK FOR PENDING ACTIONS (Context Tracking) ---
        # Check if the user is in the middle of a multi-turn action
        pending_action = context_manager.get_user_state(sender, 'pending_action')
        if pending_action:
            print(f"  🔄 User {sender} has pending action: {pending_action}")
            if pending_action == 'setting_reminder':
                # This message is likely the time component for the reminder
                # Delegate to the reminder manager to handle this part of the conversation
                # Pass the original reminder data and the current message (time input)
                reminder_data = context_manager.get_user_state(sender, 'reminder_data', {})
                print(f"  📝 Passing follow-up for reminder setup: {message}")
                # Call a specific function in reminder_manager to handle the follow-up
                # We need to modify reminder_manager to expose this logic
                
                response = reminder_manager.handle_reminder_followup(message, sender, timestamp, reminder_data)
                
                # Clear the pending action state after handling
                context_manager.clear_user_state(sender, 'pending_action')
                context_manager.clear_user_state(sender, 'reminder_data')
                
                return response
            # Add elif blocks for other pending actions in the future
            # else:
            #     # Clear unknown pending actions
            #     context_manager.clear_user_state(sender, 'pending_action')
        # --- END PENDING ACTION CHECK ---

        # Classify intent using LLM (only if no pending action)
        intent = self.intent_classifier.classify_intent(message)
        print(f"🎯 Intent classified as: {intent}")

        # Handle feature-specific intents
        if intent == 'help':
            return self._get_help_message()

        elif intent == 'memory_management':
            return self._handle_memory_request(message, sender)
        
        elif intent == 'hotel_booking':
            print(f"  🏨 Routing hotel booking request for user {sender} to CDP service.")
            # Pass the message, sender ID, and the global context manager's data store
            # The hotel_booking feature will manage starting the CDP subprocess and calling its API.
            return handle_booking_request(message, sender, context_manager.user_contexts)
    
        elif intent == 'web_search':
            # Notify user that we're searching
            search_query = web_search.extract_search_query(message)
            if search_query:
                # Send immediate notification through the iMessage interface
                from integrations.imessage_interface import imessage_interface # Already imported
                notification_msg = f"🔍 Searching the web for '{search_query}'... (this might take a moment)"
                imessage_interface.send_message(notification_msg, sender)
                print(f"🔔 Sent search notification to {sender}")

            # Perform the actual search
            response = web_search.handle_search_request(message)
            return response

        elif intent == 'analytics':
            return analytics.get_user_analytics(sender)

        elif intent == 'reminder_management':
            # The reminder manager might initiate a multi-turn conversation
            # It should set the state if it needs more information
            response = reminder_manager.handle_reminder_request(message, sender, timestamp)
            # The reminder manager is responsible for setting context_manager.set_user_state(...)
            # if it starts a multi-turn process.
            return response

        # --- Handle Time Queries with Correct Timestamp ---
        elif intent == 'time_query':
            # --- DEBUG: Add these print statements ---
            print(f"  🎯 DEBUG: Handling time_query intent.")
            print(f"  🎯 DEBUG: Raw timestamp received by process_incoming_message: {timestamp} (type: {type(timestamp)})")
            # --- END DEBUG ---

            # Ensure timestamp is in the correct string format for time_manager
            timestamp_str = None
            if timestamp:
                if isinstance(timestamp, datetime.datetime):
                    try:
                        timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
                        # --- DEBUG ---
                        print(f"  🔄 DEBUG: Converted datetime to string: {timestamp_str}")
                        # --- END DEBUG ---
                    except Exception as e:
                        print(f"  ⚠️ DEBUG: Error converting datetime timestamp: {e}")
                elif isinstance(timestamp, str):
                    if timestamp not in ['Unknown time', 'None']:
                        timestamp_str = timestamp
                        # --- DEBUG ---
                        print(f"  ✅ DEBUG: Using existing valid string timestamp: {timestamp_str}")
                        # --- END DEBUG ---
                    else:
                        print(f"  ⚠️ DEBUG: Received string timestamp is invalid: '{timestamp}'")
                else:
                    print(f"  ⚠️ DEBUG: Received timestamp is unexpected type: {type(timestamp)}")
            else:
                print(f"  ⚠️ DEBUG: No timestamp received (it is None).")

            # --- DEBUG ---
            print(f"  📤 DEBUG: Calling handle_time_query with message_timestamp: '{timestamp_str}'")
            # --- END DEBUG ---

            response = handle_time_query(message, timestamp_str)
            # --- DEBUG ---
            print(f"  📥 DEBUG: handle_time_query returned: '{response}'")
            # --- END DEBUG ---
            return response

        elif intent == 'date_query':
             # Apply the same logic for date_query
             timestamp_str = None
             if timestamp:
                 if isinstance(timestamp, datetime.datetime):
                     try:
                         timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
                         print(f"  🔄 DEBUG: Converted datetime to string for date_query: {timestamp_str}")
                     except Exception as e:
                         print(f"  ⚠️ DEBUG: Error converting datetime timestamp for date_query: {e}")
                 elif isinstance(timestamp, str) and timestamp not in ['Unknown time', 'None']:
                      timestamp_str = timestamp
                      print(f"  ✅ DEBUG: Using existing valid string timestamp for date_query: {timestamp_str}")
             return handle_date_query(message, timestamp_str)

        elif intent == 'day_query':
             # Apply the same logic for day_query
             timestamp_str = None
             if timestamp:
                 if isinstance(timestamp, datetime.datetime):
                     try:
                         timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
                         print(f"  🔄 DEBUG: Converted datetime to string for day_query: {timestamp_str}")
                     except Exception as e:
                         print(f"  ⚠️ DEBUG: Error converting datetime timestamp for day_query: {e}")
                 elif isinstance(timestamp, str) and timestamp not in ['Unknown time', 'None']:
                      timestamp_str = timestamp
                      print(f"  ✅ DEBUG: Using existing valid string timestamp for day_query: {timestamp_str}")
             return handle_day_query(message, timestamp_str)

        # --- Handle Draft Message Intent ---
        elif intent == 'draft_message':
            return self._handle_draft_message_request(message, sender)
        # --- End Draft Message Handling ---

        elif intent == 'special_command':
            return self._handle_special_command(message, sender)

        # For conversation and other intents, let the LLM handle it with context
        response = self.assistant.get_response(message, sender, timestamp) # Pass timestamp here

        # Clean up markdown formatting if needed
        cleaned_response = self._clean_response_formatting(response)
        return cleaned_response

    def _clean_response_formatting(self, response):
        """Clean up markdown formatting from LLM responses"""
        if not response:
            return response

        # Remove bold formatting (**text**)
        cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', response)

        # Remove italic formatting (*text* or _text_)
        cleaned = re.sub(r'(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)', r'\1', cleaned)
        cleaned = re.sub(r'(?<!_)_(?!_)(.*?)(?<!_)_(?!_)', r'\1', cleaned)

        # Remove inline code formatting (`text`)
        cleaned = re.sub(r'`(.*?)`', r'\1', cleaned)

        return cleaned
    
    def process_incoming_reaction(self, emoji, reactor_id, original_message_text, timestamp):
        """
        Process an incoming reaction to a message sent by the assistant.
        Args:
            emoji (str): The emoji used for the reaction (e.g., '👍', '❤️').
            reactor_id (str): The handle ID of the user who reacted.
            original_message_text (str): The text of the message that was reacted to.
            timestamp (datetime/str): When the reaction was received.
        Returns:
            str or None: An optional response message.
        """
        print(f"  🎭 Handling reaction '{emoji}' from '{reactor_id}' to message '{original_message_text[:50]}...'")

        # --- Simple Reaction Interpretation ---
        # This is a basic example. A more advanced system might use an LLM or rules.
        response_text = None
        if emoji in ['👍', '👌', '✅']:
            response_text = "Glad that hit the spot! 😊"
        elif emoji in ['❤️', '💕', '😍']:
            response_text = "Aww, you're making me blush! ❤️"
        elif emoji in ['😂', '🤣', '😆']:
            response_text = "Haha, glad I could get a laugh out of you! 😄"
        elif emoji in ['😢', '😭', '😞']:
            response_text = "Oh no! Did I say something wrong? Let's talk about it. 💙"
        else:
            # Generic acknowledgment or no response
            # response_text = f"Thanks for the {emoji}!" # Optional generic response
            pass

        # --- Update Context (Optional) ---
        # You could store this reaction in the context manager to influence future responses.
        # from core.context_manager import context_manager
        # context_manager.update_user_context(
        #     reactor_id,
        #     f"last_reaction_{hash(original_message_text[:20])}", # Simple key based on message snippet
        #     {'emoji': emoji, 'message': original_message_text[:50], 'timestamp': timestamp.isoformat() if hasattr(timestamp, 'isoformat') else str(timestamp)}
        # )

        # --- Influence Future Responses (Conceptual) ---
        # The main assistant LLM (`self.assistant.get_response`) could be modified to
        # receive this reaction context and use it to tailor its personality or responses.
        # For example, if the user frequently uses laughing emojis, the assistant
        # could be slightly more playful.

        if response_text:
            print(f"  🤖 Assistant's reaction response: {response_text}")
            return response_text
        else:
            print(f"  🤖 No specific response generated for reaction '{emoji}'.")
            return None # No automatic text reply

    def _handle_memory_request(self, message, user_id):
        """Handle memory management requests by storing facts in ContextManager"""
        # Simple approach: Store the entire message after "Remember that" or similar
        # More sophisticated NLP could extract key-value pairs, but this is a start.
        message_lower = message.lower().strip()

        # Define triggers for memory storage
        memory_triggers = [
            "remember that ",
            "you should know ",
            "keep in mind ",
            "just so you know, " # Add common phrasings
        ]

        fact_to_remember = None
        for trigger in memory_triggers:
            if message_lower.startswith(trigger):
                # Extract the fact part after the trigger
                fact_to_remember = message[len(trigger):].strip()
                break

        if fact_to_remember:
            # Decide how to store this. Options:
            # 1. Store as a generic 'fact_X' key
            # 2. Try to parse key-value (e.g., "my name is John" -> key='name', value='John') - More complex NLP needed
            # 3. Store the whole thing as a list under 'remembered_facts'

            # Option 1: Store with a generic key, appending if multiple facts
            # Get existing facts list or initialize
            # existing_facts = context_manager.get_user_context(user_id).get('remembered_facts', [])
            # existing_facts.append(fact_to_remember)
            # context_manager.update_user_context(user_id, 'remembered_facts', existing_facts)

            # Option 3: Store as individual entries (simpler for retrieval in prompt)
            # Let's use a simple counter for unique keys
            import uuid # Or use a simple incrementing counter stored per user
            fact_key = f"fact_{uuid.uuid4().hex[:8]}" # e.g., fact_a1b2c3d4
            context_manager.update_user_context(user_id, fact_key, fact_to_remember)

            return f"Got it! I've remembered: '{fact_to_remember}'. I'll keep that in mind for our chats. 😊"
        else:
            # If it doesn't match the simple trigger pattern, give a general response
            # Or, you could try to parse it anyway with more NLP
            return f"I'm here to remember things that are important to you! Try saying something like 'Remember that I like hiking' or 'You should know my sister's name is Sarah'."

    # Original simple response (commented out)
    # return f"I'll remember that about you! I'm keeping track of personal details that are important to you. Is there anything specific you'd like me to remember?"

    def _handle_special_command(self, message, sender):
        """Handle special commands"""
        command = message.lower().strip()

        if command == "reset" or command == "clear":
            self.assistant.clear_conversation_history(sender)
            return "Conversation history cleared! We can start fresh 😊"
        elif command == "status":
            return "I'm here and ready to help! What can I do for you today?"
        elif command == "stats":
            return analytics.get_user_analytics(sender)

        return "I'm not sure what that command means. Try 'help' for available commands!"

    def _get_help_message(self):
        """Return help message with available features"""
        return """Here's what I can help you with:

🌟 Chat & Support: Just talk to me like a friend!
⏰ Reminders: "Remind me to drink water in 5 mins" or "My reminders"
🔍 Search: "What's the weather today?" or "Search for pizza recipes"
🏨 Hotel booking: "Book a hotel in NewYork from 25th Sep to 2ndOct for 4 people"

Just message me anything and I'll figure out how to help! 💕"""

# Global message handler instance
message_handler = MessageHandler()