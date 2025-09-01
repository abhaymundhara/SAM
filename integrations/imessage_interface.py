# integrations/imessage_interface.py
import sqlite3
import subprocess
import os
import datetime
import time
import json
import time
from pathlib import Path
from config.settings import DB_PATH, BASE_DIR
from core.message_handler import message_handler

class iMessageInterface:
    def __init__(self):
        self.check_interval = 5  # seconds
        self.last_processed_message_file = BASE_DIR / "data" / "last_processed.json"
        self.last_processed_message_file.parent.mkdir(exist_ok=True)
        self.last_processed_id = self._load_last_processed_id()
        # Apple's timestamp epoch (January 1, 2001, UTC)
        self.apple_epoch = datetime.datetime(2001, 1, 1, tzinfo=datetime.timezone.utc)

    def _load_last_processed_id(self):
        """Load the last processed message ID"""
        if self.last_processed_message_file.exists():
            try:
                with open(self.last_processed_message_file, 'r') as f:
                    data = json.load(f)
                    return data.get('last_id', 0)
            except Exception as e:
                print(f"Error loading last processed ID: {e}")
                return 0
        return 0

    def _save_last_processed_id(self, message_id):
        """Save the last processed message ID"""
        try:
            with open(self.last_processed_message_file, 'w') as f:
                json.dump({'last_id': message_id, 'timestamp': datetime.datetime.now().isoformat()}, f)
        except Exception as e:
            print(f"Error saving last processed ID: {e}")
            pass # Fail silently

    def _initialize_last_message_id(self):
        """Initialize by getting the current highest message ID to avoid processing old messages"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            # Get the maximum ROWID from the message table
            cursor.execute("SELECT MAX(ROWID) FROM message")
            result = cursor.fetchone()
            conn.close()

            if result and result[0]:
                current_max_id = result[0]
                # Only update if the current max ID is higher than the last processed
                if current_max_id > self.last_processed_id:
                    self.last_processed_id = current_max_id
                    self._save_last_processed_id(current_max_id)
                print(f"🔄 Initialized message tracking at ID: {current_max_id}")
            else:
                print("🔄 Initialized message tracking. No messages found in database.")
        except Exception as e:
            print(f"Warning: Could not initialize message tracking: {e}")

    # integrations/imessage_interface.py (Inside _apple_timestamp_to_human)
    def _apple_timestamp_to_human(self, apple_timestamp):
        """
        Convert Apple's timestamp (nanoseconds since 2001-01-01 UTC) to a human-readable,
        localized string in the format "YYYY-MM-DD HH:MM:SS".
        """
        # --- DEBUG: Print raw input ---
        print(f"  🕰️ Converting Apple timestamp: {apple_timestamp} (type: {type(apple_timestamp)})")
        # --- END DEBUG ---
        
        apple_timestamp = int(apple_timestamp)

            # Apple timestamps are in nanoseconds since 2001-01-01 00:00:00 UTC
        seconds_since_epoch = apple_timestamp / 1_000_000_000.0

            # Create a timezone-aware UTC datetime object
        message_datetime_utc = self.apple_epoch + datetime.timedelta(seconds=seconds_since_epoch)

            # Convert to system's local timezone
        message_datetime_local = message_datetime_utc.astimezone()

            # Format as string
        result_str = message_datetime_local.strftime("%Y-%m-%d %H:%M:%S")
            
            # --- DEBUG: Print successful conversion ---
        print(f"  🕰️ Conversion successful: {result_str}")
            # --- END DEBUG ---
            
        return result_str

    def get_new_messages(self):
        """Get only new messages that haven't been processed yet"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # --- Updated Query: Get more context about the chat and handle ---
            # This query attempts to get the chat identifier and handle details
            # which might give us a better clue about the recipient.
            query = """
            SELECT 
                m.ROWID, 
                m.date, 
                m.text, 
                m.is_from_me, 
                h.id as handle_id, 
                h.country, 
                h.service, -- e.g., 'iMessage', 'SMS'
                c.chat_identifier, -- This is often a GUID for the chat
                c.display_name,
                c.group_id -- Might be useful for group chats
            FROM message m
            LEFT JOIN handle h ON m.handle_id = h.ROWID
            LEFT JOIN chat_message_join cmj ON m.ROWID = cmj.message_id
            LEFT JOIN chat c ON cmj.chat_id = c.ROWID
            WHERE m.ROWID > ? AND m.text IS NOT NULL AND m.cache_has_attachments = 0
            ORDER BY m.ROWID ASC
            LIMIT 50
            """

            cursor.execute(query, (self.last_processed_id,))
            rows = cursor.fetchall()

            messages = []
            max_id = self.last_processed_id

            for row in rows:
                rowid, date, text, is_from_me, handle_id, country, service, chat_identifier, display_name, group_id = row
                if rowid > max_id:
                    max_id = rowid

                # Only process messages from others (not from me)
                if not is_from_me and text:
                    message_datetime = self._apple_timestamp_to_human(date)
                    
                    # --- Enhanced Identifier Selection ---
                    # Log all available identifiers for debugging
                    print(f"  📎 Message DB Info for sender '{handle_id}':")
                    print(f"     handle_id (from DB): {handle_id}")
                    print(f"     service: {service}")
                    print(f"     chat_identifier (GUID): {chat_identifier}")
                    print(f"     display_name: {display_name}")
                    print(f"     group_id: {group_id}")
                    print(f"     country: {country}")
                    
                    # Prioritize identifiers for replying:
                    # 1. chat_identifier (GUID) - Might work for direct chats if treated as a 'chat id'
                    # 2. handle_id (email/phone) - The standard attempt
                    # For now, still default to handle_id but log the others.
                    best_sender_id = handle_id # Default, known to be problematic
                    
                    # Determine if it's a group chat
                    # A chat_identifier that is a GUID and no single handle_id often indicates a group
                    # Or if display_name is significantly different from handle_id
                    is_group_chat = bool(chat_identifier and (not handle_id or '@' not in (handle_id or ''))) # Simplified logic

                    messages.append({
                        'rowid': rowid,
                        'date': message_datetime,
                        'text': text,
                        'sender': best_sender_id, # Still using handle_id for now
                        'original_handle_id': handle_id,
                        'service': service,
                        'chat_guid': chat_identifier, # Include GUID for potential use
                        'display_name': display_name,
                        'is_from_me': bool(is_from_me),
                        'is_group_chat': is_group_chat,
                        'raw_db_data': { # Include raw data for extreme debugging if needed
                            'country': country,
                            'group_id': group_id
                        }
                    })

            # Update last processed ID
            if max_id > self.last_processed_id:
                self.last_processed_id = max_id
                self._save_last_processed_id(max_id)

            conn.close()
            return messages

        except Exception as e:
            print(f"Error reading messages: {e}")
            import traceback
            traceback.print_exc()
            return []


    def _list_buddies(self):
        """Debug function to list all buddies and their identifiers."""
        try:
            print("🔍 Debug: Listing iMessage buddies...")
            # AppleScript to list buddy names and IDs
            # This script attempts to get both the 'name' and the internal 'id' of buddies
            script = '''
            tell application "Messages"
                set serviceID to id of service "iMessage"
                set buddyList to every buddy of service "iMessage"
                set outputList to {}
                repeat with aBuddy in buddyList
                    set buddyName to name of aBuddy
                    set buddyID to id of aBuddy
                    set end of outputList to (buddyName & " (" & buddyID & ")")
                end repeat
                return outputList
            end tell
            '''
            result = subprocess.run(
                ['osascript', '-e', script],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0:
                buddies = result.stdout.strip()
                if buddies:
                    print("   Buddies found:")
                    # The output might be a list-like string, try to parse it
                    # This can be tricky, so we'll just print it raw for now
                    print(f"   {buddies}")
                else:
                    print("   No buddies found or empty list returned.")
            else:
                print(f"   Error listing buddies: {result.stderr.strip()}")
        except subprocess.TimeoutExpired:
            print("   ⏰ Timeout while trying to list buddies.")
        except Exception as e:
            print(f"   💥 Error listing buddies: {e}")
            import traceback
            traceback.print_exc()

    # Also, add a simpler version if the complex one fails
    def _list_buddy_names(self):
        """Simpler debug function to list buddy names."""
        try:
            print("🔍 Debug: Listing iMessage buddy names (simpler)...")
            script = 'tell application "Messages" to name of every buddy of service "iMessage"'
            result = subprocess.run(
                ['osascript', '-e', script],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0:
                names_output = result.stdout.strip()
                if names_output:
                    # Attempt to parse the list-like string returned by AppleScript
                    # It often looks like "name1, name2, name3"
                    names = [name.strip().strip('"') for name in names_output.split(",")]
                    print(f"   Buddy names found ({len(names)}):")
                    for i, name in enumerate(names, 1):
                        print(f"     {i}. {name}")
                else:
                    print("   No buddy names found or empty list returned.")
            else:
                print(f"   Error listing buddy names: {result.stderr.strip()}")
        except subprocess.TimeoutExpired:
            print("   ⏰ Timeout while trying to list buddy names.")
        except Exception as e:
            print(f"   💥 Error listing buddy names: {e}")
            import traceback
            traceback.print_exc()

    def _find_buddy_identifier(self, original_recipient):
        """
        Attempt to find a more robust identifier for the recipient
        by querying the chat.db handles table.
        This is a fallback if the direct handle_id fails.
        """
        try:
            # The original_recipient is likely the handle_id from the message table (e.g., email)
            # We can try to see if it exists in the handle table and use it directly.
            # If the handle_id is an email, sometimes Messages expects the service prefix.
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Check if the original_recipient exists as an ID in the handle table
            cursor.execute("SELECT ROWID, id FROM handle WHERE id = ?", (original_recipient,))
            result = cursor.fetchone()
            conn.close()

            if result:
                # The handle ID exists. Sometimes prefixing with 'iMessage;' works.
                # Or, we just try the handle ID itself.
                potential_ids = [
                    original_recipient, # Try the ID as-is (email or phone)
                    f"iMessage;{original_recipient}", # Try with iMessage prefix
                    # Add other potential prefixes if needed based on testing
                ]
                return potential_ids
            else:
                # If not found, return the original as the only option to try
                print(f"  ℹ️  Handle ID '{original_recipient}' not found uniquely in database.")
                return [original_recipient]

        except Exception as e:
            print(f"  ⚠️  Error finding buddy identifier for '{original_recipient}': {e}")
            return [original_recipient] # Fallback to original
        
    def get_new_reactions(self):
        """Get new reactions to messages sent by the assistant."""
        # This is a simplified conceptual example.
        # The actual query would depend on the exact schema of your chat.db
        # and how reactions are stored.
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Hypothetical query to get new reactions associated with messages
            # sent by the user (the assistant). You'd need the assistant's
            # handle_id or a way to identify its messages.
            # `associations` table or similar often links reactions to messages.
            query = """
            SELECT 
                a.ROWID as reaction_id,
                a.message_id, -- The message that was reacted to
                a.associated_message_guid, -- GUID of the message that was reacted to
                a.associated_message_part, -- Part of the message (often '0')
                a.associated_message_type, -- Type of association (1000 for reactions?)
                a.associated_message_range_location, -- Location within message
                a.associated_message_range_length, -- Length of range
                a.associated_message_balloon_bundle_id, -- Balloon bundle ID
                a.associated_message_app_display_name, -- App display name
                a.associated_message_summary_text, -- Summary text (often the emoji)
                a.associated_message_transcript_style, -- Transcript style
                h.id as reactor_handle_id, -- Who reacted
                m.text as original_message_text, -- Text of the message reacted to
                m.date as reaction_date -- When the reaction was added
            FROM message a
            JOIN handle h ON a.handle_id = h.ROWID
            JOIN message m ON a.associated_message_guid = m.guid -- Join to get original message
            WHERE a.ROWID > ? 
              AND a.is_from_me = 0 -- Reactions from others
              AND a.associated_message_type = 1000 -- Assuming 1000 is the type for reactions
              AND a.associated_message_summary_text IS NOT NULL -- Has an emoji/reaction
            ORDER BY a.ROWID ASC
            LIMIT 50
            """
            # You would need to track the last processed reaction ID, similar to messages.
            # self.last_processed_reaction_id = self._load_last_processed_reaction_id()
            # cursor.execute(query, (self.last_processed_reaction_id,))

            # ... execute query, process results, update last_processed_reaction_id ...

            conn.close()
            # Return a list of reaction dictionaries
            # reactions = []
            # for row in rows:
            #     reactions.append({
            #         'reaction_id': row[0],
            #         'message_id': row[1],
            #         'emoji': row[13], # associated_message_summary_text
            #         'reactor': row[12], # reactor_handle_id
            #         'original_message': row[14], # original_message_text
            #         'timestamp': row[15] # reaction_date
            #     })
            # return reactions
            return [] # Placeholder until implemented correctly

        except Exception as e:
            print(f"Error reading reactions: {e}")
            import traceback
            traceback.print_exc()
            return []

    def send_reaction(self, message_guid, emoji):
        """
        Send a reaction (emoji) to a specific message.
        This is complex and often involves GUI scripting.
        """
        try:
            # This AppleScript is highly conceptual and likely needs significant adjustment.
            # It attempts to find a message by its text (fragile) and click the reaction button.
            # Finding by GUID directly is even harder with AppleScript.
            # A more robust solution might involve interacting with the macOS Accessibility API
            # or using a tool like `cliclick` alongside AppleScript.
            script = f'''
            tell application "Messages"
                activate
                tell application "System Events"
                    -- This part is very fragile and depends on the exact UI layout
                    -- You would need to find the specific chat window and message balloon
                    -- This is just a placeholder for the concept.
                    -- set chatWindow to window "ChatName" of application process "Messages"
                    -- set targetMessage to UI element of group "Messages" of scroll area 1 of splitter group 1 of chatWindow whose value of attribute "AXValue" contains "Message Text"
                    -- if targetMessage exists then
                    --     -- Click the reaction button (often a smiley face or + icon)
                    --     -- click button "ReactionButton" of UI element 1 of targetMessage
                    --     -- Then select the emoji from the picker (very complex)
                    --     -- This is not a working script, just illustrates the difficulty.
                    -- end if
                end tell
            end tell
            '''
            # Due to complexity, sending reactions via AppleScript is often not implemented
            # or is very fragile. Logging the intent is a start.
            print(f"  🎭 Attempting to send reaction '{emoji}' to message GUID '{message_guid}' (Not implemented in this example)")
            # result = subprocess.run(['osascript', '-e', script], check=True, capture_output=True, text=True)
            # return True
            return False # Placeholder
        except subprocess.CalledProcessError as e:
            print(f"AppleScript error sending reaction: {e.stderr}")
        except Exception as e:
            print(f"General error sending reaction: {e}")
        return False

    def send_message(self, message, recipient, is_group_chat=False):
        """
        Send message via AppleScript.
        Uses the simpler, proven syntax that works.
        """
        temp_file_path = None
        try:
            # Create a temporary file for the message content
            temp_dir = Path.home() / "Library" / "Application Support" / "SAM"
            temp_dir.mkdir(exist_ok=True)
            temp_file_path = temp_dir / f"msg_{int(time.time() * 1000000)}.txt"

            with open(temp_file_path, 'w', encoding='utf-8') as f:
                f.write(message)

            print(f"  📄 Message written to temp file: {temp_file_path}")
            print(f"  📧 Attempting to send to recipient identifier: '{recipient}'")
            
            # --- Use the simpler, working AppleScript command ---
            # This avoids the "Invalid key form" error seen with the 'of service' syntax.
            apple_script_command = f'tell application "Messages" to send (read (POSIX file "{temp_file_path}") as «class utf8») to buddy "{recipient}"'
            
            print(f"    📨 Executing AppleScript...")
            result = subprocess.run(
                ['osascript', '-e', apple_script_command],
                check=True, # Raise exception on non-zero exit code
                capture_output=True,
                text=True,
                timeout=30
            )
            
            print(f"    ✅ AppleScript execution successful.")
            os.remove(temp_file_path) # Clean up on success
            return True

        except subprocess.CalledProcessError as e:
            print(f"  ❌ AppleScript execution failed for '{recipient}': {e.stderr.strip()}")
            print(f"     Standard Output: {e.stdout.strip()}")
        except subprocess.TimeoutExpired:
            print(f"  ⏰ AppleScript execution timed out for '{recipient}'.")
        except Exception as e:
            print(f"  💥 General error in send_message for '{recipient}': {e}")
            import traceback
            traceback.print_exc()
        finally:
            # Ensure cleanup happens even if an unexpected error occurs
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                    print(f"  🧹 Cleaned up temp file: {temp_file_path}")
                except Exception as cleanup_e:
                    print(f"  ⚠️  Error cleaning up temp file {temp_file_path}: {cleanup_e}")
        return False # Return False if sending failed
    
    def get_buddy_list(self):
        """
        Retrieve the list of available iMessage buddies.
        Tries multiple AppleScript methods for robustness.
        """
        try:
            print("  📇 Fetching iMessage buddy list...")
            
            # --- Method 1: Try the standard service approach ---
            script_v1 = 'tell application "Messages" to name of every buddy of service "iMessage"'
            
            # --- Method 2: Try referencing the service by its identifier ---
            script_v2 = '''
            tell application "Messages"
                set imService to service id "iMessage"
                return name of every buddy of imService
            end tell
            '''
            
            # --- Method 3: Try without specifying the service (often works) ---
            script_v3 = 'tell application "Messages" to name of every buddy'
            
            commands_to_try = [script_v1, script_v2, script_v3]
            buddy_names = []

            for i, script in enumerate(commands_to_try, 1):
                try:
                    print(f"    📨 Trying buddy list method {i}...")
                    result = subprocess.run(
                        ['osascript', '-e', script],
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    if result.returncode == 0:
                        names_output = result.stdout.strip()
                        if names_output:
                            # Parse the list-like string
                            names = [name.strip().strip('"') for name in names_output.split(",")]
                            print(f"    ✅ Buddy list method {i} succeeded. Found {len(names)} buddies.")
                            buddy_names = names
                            break # Success, stop trying
                        else:
                            print(f"    ⚠️ Buddy list method {i} returned empty.")
                    else:
                        print(f"    ⚠️ Buddy list method {i} failed: {result.stderr.strip()}")
                except subprocess.TimeoutExpired:
                    print(f"    ⏰ Buddy list method {i} timed out.")
                except Exception as e:
                    print(f"    💥 Buddy list method {i} error: {e}")

            if buddy_names:
                print(f"  👥 Final buddy list: {buddy_names}")
                return buddy_names
            else:
                print(f"  ❌ All buddy list methods failed.")
                return []

        except Exception as e:
            print(f"  💥 Unexpected error in get_buddy_list: {e}")
            import traceback
            traceback.print_exc()
            return []

    def monitor_messages_and_reactions(self):
        """Monitor for new messages and reactions."""
        print("🔄 Starting message and reaction monitoring...")
        self._initialize_last_message_id() # Initialize for messages
        # self._initialize_last_reaction_id() # Initialize for reactions (would need implementation)
        while True:
            try:
                # Get new messages (existing logic)
                new_messages = self.get_new_messages()
                if new_messages:
                    print(f"📬 Found {len(new_messages)} new message(s) to process")

                # Get new reactions (new logic)
                new_reactions = self.get_new_reactions()
                if new_reactions:
                    print(f"🎭 Found {len(new_reactions)} new reaction(s) to process")

                # Process new messages
                for msg in new_messages:
                    print(f"📥 Processing message from {msg['sender']}: {msg['text'][:50]}...")
                    # Pass timestamp to process_incoming_message
                    response = message_handler.process_incoming_message(msg['text'], msg['sender'], msg['date'])
                    if response:
                        # --- OPTION 1: Send Main Response First, Then Pending Messages ---
                        # Send the main (or first) response first
                        success_main = self.send_message(response, msg['sender'], msg.get('is_group_chat', False))
                        if success_main:
                            print(f"💬 Replied to {msg['sender']}: {response[:50]}...") # Log first 50 chars
                        else:
                            print(f"❌ Failed to send main response to {msg['sender']}")

                        # Then, check for and send pending messages
                        while hasattr(message_handler, 'assistant') and message_handler.assistant.has_pending_messages(msg['sender']):
                            pending_msg = message_handler.assistant.get_next_pending_message(msg['sender'])
                            if pending_msg:
                                success_pending = self.send_message(pending_msg, msg['sender'], msg.get('is_group_chat', False))
                                if success_pending:
                                    print(f"📤 Sent pending message to {msg['sender']}: {pending_msg[:50]}...") # Log first 50 chars
                                else:
                                    print(f"❌ Failed to send pending message to {msg['sender']}")
                                time.sleep(0.5) # Small delay
                            else:
                                break 

                # Process new reactions
                for reaction in new_reactions:
                    print(f"🎭 Processing reaction '{reaction['emoji']}' from {reaction['reactor']} to message: {reaction['original_message'][:30]}...")
                    # Call a new handler for reactions
                    response = message_handler.process_incoming_reaction(
                        reaction['emoji'],
                        reaction['reactor'],
                        reaction['original_message'],
                        reaction['timestamp']
                    )
                    # Reactions typically don't trigger text replies, but the assistant could acknowledge
                    # or the reaction could influence future context. If a response is needed:
                    # if response:
                    #     self.send_message(response, reaction['reactor'], ...) # Determine if group chat etc.

            except KeyboardInterrupt:
                print("\n👋 Shutting down message/reaction monitoring...")
                break
            except Exception as e:
                print(f"Error in message/reaction monitoring loop: {e}")
                import traceback
                traceback.print_exc()

            time.sleep(self.check_interval)

# Global iMessage interface instance
imessage_interface = iMessageInterface()