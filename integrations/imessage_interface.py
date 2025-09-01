

import sqlite3

import subprocess

import os

import datetime

import time

import json

from pathlib import Path

from config.settings import DB_PATH, BASE_DIR

from core.message_handler import message_handler



class iMessageInterface:

    def __init__(self):

        self.check_interval = 5

        self.last_processed_message_file = BASE_DIR / "data" / "last_processed.json"

        self.last_processed_message_file.parent.mkdir(exist_ok=True)

        self.last_processed_id = self._load_last_processed_id()


        self.apple_epoch = datetime.datetime(2001, 1, 1, tzinfo=datetime.timezone.utc)


        self.debug = False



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

            pass



    def _initialize_last_message_id(self):

        """Initialize by getting the current highest message ID to avoid processing old messages"""

        try:

            conn = sqlite3.connect(DB_PATH)

            cursor = conn.cursor()


            cursor.execute("SELECT MAX(ROWID) FROM message")

            result = cursor.fetchone()

            conn.close()



            if result and result[0]:

                current_max_id = result[0]


                if current_max_id > self.last_processed_id:

                    self.last_processed_id = current_max_id

                    self._save_last_processed_id(current_max_id)

                print(f"🔄 Initialized message tracking at ID: {current_max_id}")

            else:

                print("🔄 Initialized message tracking. No messages found in database.")

        except Exception as e:

            print(f"Warning: Could not initialize message tracking: {e}")




    def _apple_timestamp_to_human(self, apple_timestamp):

        """
        Convert Apple's timestamp (nanoseconds since 2001-01-01 UTC) to a human-readable,
        localized string in the format "YYYY-MM-DD HH:MM:SS".
        """

        if self.debug:


            print(f"  🕰️ Converting Apple timestamp: {apple_timestamp} (type: {type(apple_timestamp)})")


        

        apple_timestamp = int(apple_timestamp)




        seconds_since_epoch = apple_timestamp / 1_000_000_000.0




        message_datetime_utc = self.apple_epoch + datetime.timedelta(seconds=seconds_since_epoch)




        message_datetime_local = message_datetime_utc.astimezone()




        result_str = message_datetime_local.strftime("%Y-%m-%d %H:%M:%S")

            

        if self.debug:


            print(f"  🕰️ Conversion successful: {result_str}")


            

        return result_str



    def get_new_messages(self):

        """Get only new messages that haven't been processed yet"""

        try:

            conn = sqlite3.connect(DB_PATH)

            cursor = conn.cursor()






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




                if not is_from_me and text:

                    message_datetime = self._apple_timestamp_to_human(date)

                    



                    print(f"  📎 Message DB Info for sender '{handle_id}':")

                    print(f"     handle_id (from DB): {handle_id}")

                    print(f"     service: {service}")

                    print(f"     chat_identifier (GUID): {chat_identifier}")

                    print(f"     display_name: {display_name}")

                    print(f"     group_id: {group_id}")

                    print(f"     country: {country}")

                    





                    best_sender_id = handle_id

                    




                    is_group_chat = bool(chat_identifier and (not handle_id or '@' not in (handle_id or '')))



                    messages.append({

                        'rowid': rowid,

                        'date': message_datetime,

                        'text': text,

                        'sender': best_sender_id,

                        'original_handle_id': handle_id,

                        'service': service,

                        'chat_guid': chat_identifier,

                        'display_name': display_name,

                        'is_from_me': bool(is_from_me),

                        'is_group_chat': is_group_chat,

                        'raw_db_data': {

                            'country': country,

                            'group_id': group_id

                        }

                    })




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




            conn = sqlite3.connect(DB_PATH)

            cursor = conn.cursor()




            cursor.execute("SELECT ROWID, id FROM handle WHERE id = ?", (original_recipient,))

            result = cursor.fetchone()

            conn.close()



            if result:



                potential_ids = [

                    original_recipient,

                    f"iMessage;{original_recipient}",


                ]

                return potential_ids

            else:


                print(f"  ℹ️  Handle ID '{original_recipient}' not found uniquely in database.")

                return [original_recipient]



        except Exception as e:

            print(f"  ⚠️  Error finding buddy identifier for '{original_recipient}': {e}")

            return [original_recipient]

        

    def get_new_reactions(self):

        """Get new reactions to messages sent by the assistant."""




        try:

            conn = sqlite3.connect(DB_PATH)

            cursor = conn.cursor()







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









            conn.close()













            return []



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



            print(f"  🎭 Attempting to send reaction '{emoji}' to message GUID '{message_guid}' (Not implemented in this example)")



            return False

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


            temp_dir = Path.home() / "Library" / "Application Support" / "SAM"

            temp_dir.mkdir(exist_ok=True)

            temp_file_path = temp_dir / f"msg_{int(time.time() * 1000000)}.txt"



            with open(temp_file_path, 'w', encoding='utf-8') as f:

                f.write(message)



            print(f"  📄 Message written to temp file: {temp_file_path}")

            print(f"  📧 Attempting to send to recipient identifier: '{recipient}'")

            



            apple_script_command = f'tell application "Messages" to send (read (POSIX file "{temp_file_path}") as «class utf8») to buddy "{recipient}"'

            

            print(f"    📨 Executing AppleScript...")

            result = subprocess.run(

                ['osascript', '-e', apple_script_command],

                check=True,

                capture_output=True,

                text=True,

                timeout=30

            )

            

            print(f"    ✅ AppleScript execution successful.")

            os.remove(temp_file_path)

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


            if temp_file_path and os.path.exists(temp_file_path):

                try:

                    os.remove(temp_file_path)

                    print(f"  🧹 Cleaned up temp file: {temp_file_path}")

                except Exception as cleanup_e:

                    print(f"  ⚠️  Error cleaning up temp file {temp_file_path}: {cleanup_e}")

        return False

    

    def get_buddy_list(self):

        """
        Retrieve the list of available iMessage buddies.
        Tries multiple AppleScript methods for robustness.
        """

        try:

            print("  📇 Fetching iMessage buddy list...")

            


            script_v1 = 'tell application "Messages" to name of every buddy of service "iMessage"'

            


            script_v2 = '''
            tell application "Messages"
                set imService to service id "iMessage"
                return name of every buddy of imService
            end tell
            '''

            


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


                            names = [name.strip().strip('"') for name in names_output.split(",")]

                            print(f"    ✅ Buddy list method {i} succeeded. Found {len(names)} buddies.")

                            buddy_names = names

                            break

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

        self._initialize_last_message_id()


        while True:

            try:


                new_messages = self.get_new_messages()

                if new_messages:

                    print(f"📬 Found {len(new_messages)} new message(s) to process")




                new_reactions = self.get_new_reactions()

                if new_reactions:

                    print(f"🎭 Found {len(new_reactions)} new reaction(s) to process")




                for msg in new_messages:

                    print(f"📥 Processing message from {msg['sender']}: {msg['text'][:50]}...")


                    response = message_handler.process_incoming_message(msg['text'], msg['sender'], msg['date'])

                    if response:



                        success_main = self.send_message(response, msg['sender'], msg.get('is_group_chat', False))

                        if success_main:

                            print(f"💬 Replied to {msg['sender']}: {response[:50]}...")

                        else:

                            print(f"❌ Failed to send main response to {msg['sender']}")




                        while hasattr(message_handler, 'assistant') and message_handler.assistant.has_pending_messages(msg['sender']):

                            pending_msg = message_handler.assistant.get_next_pending_message(msg['sender'])

                            if pending_msg:

                                success_pending = self.send_message(pending_msg, msg['sender'], msg.get('is_group_chat', False))

                                if success_pending:

                                    print(f"📤 Sent pending message to {msg['sender']}: {pending_msg[:50]}...")

                                else:

                                    print(f"❌ Failed to send pending message to {msg['sender']}")

                                time.sleep(0.5)

                            else:

                                break 




                for reaction in new_reactions:

                    print(f"🎭 Processing reaction '{reaction['emoji']}' from {reaction['reactor']} to message: {reaction['original_message'][:30]}...")


                    response = message_handler.process_incoming_reaction(

                        reaction['emoji'],

                        reaction['reactor'],

                        reaction['original_message'],

                        reaction['timestamp']

                    )







            except KeyboardInterrupt:

                print("\n👋 Shutting down message/reaction monitoring...")

                break

            except Exception as e:

                print(f"Error in message/reaction monitoring loop: {e}")

                import traceback

                traceback.print_exc()



            time.sleep(self.check_interval)




imessage_interface = iMessageInterface()

