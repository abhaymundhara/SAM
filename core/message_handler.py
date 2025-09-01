

import re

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





class MessageHandler:

    def __init__(self):

        self.assistant = assistant

        self.intent_classifier = intent_classifier

        self.allowed_users_file = ALLOWED_USERS_FILE

        self.allowed_users_file.parent.mkdir(exist_ok=True)

        self.allowed_users = self._load_allowed_users()

        self.pending_notifications = {}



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

            pass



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






    def _handle_draft_message_request(self, message, sender):

        """
        Handle requests to draft and send messages.
        Robust parsing logic for common formats.
        """

        message_original = message.strip()

        message_lower = message_original.lower()




        recipient_name = None

        message_content = None






        send_double_match = re.search(r'^send\s+"([^"]+)"\s+to\s+(\S+)', message_lower)

        if send_double_match:

            message_content = send_double_match.group(1).strip()

            recipient_name = send_double_match.group(2).strip()


            recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

        else:


            send_single_match = re.search(r"^send\s+'([^']+)' to\s+(\S+)", message_lower)

            if send_single_match:

                message_content = send_single_match.group(1).strip()

                recipient_name = send_single_match.group(2).strip()

                recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

            else:




                send_no_quote_match = re.search(r"^send\s+(.+?)\s+to\s+(\S+)", message_lower)

                if send_no_quote_match:


                    temp_content = send_no_quote_match.group(1).strip()

                    temp_recipient = send_no_quote_match.group(2).strip()

                    temp_recipient_clean = re.sub(r'[.,;!?]+$', '', temp_recipient)


                    if not re.search(r'[.!?]$', temp_content):

                        message_content = temp_content

                        recipient_name = temp_recipient_clean


                if not (recipient_name and message_content):

                    text_double_match = re.search(r'^text\s+(\S+)\s+"([^"]+)"', message_lower)

                    if text_double_match:

                        recipient_name = text_double_match.group(1).strip()

                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

                        message_content = text_double_match.group(2).strip()


                if not (recipient_name and message_content):

                    text_single_match = re.search(r"^text\s+(\S+)\s+'([^']+)'", message_lower)

                    if text_single_match:

                        recipient_name = text_single_match.group(1).strip()

                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

                        message_content = text_single_match.group(2).strip()


                if not (recipient_name and message_content):

                    msg_double_match = re.search(r'^message\s+(\S+)\s+"([^"]+)"', message_lower)

                    if msg_double_match:

                        recipient_name = msg_double_match.group(1).strip()

                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

                        message_content = msg_double_match.group(2).strip()


                if not (recipient_name and message_content):

                    msg_single_match = re.search(r"^message\s+(\S+)\s+'([^']+)'", message_lower)

                    if msg_single_match:

                        recipient_name = msg_single_match.group(1).strip()

                        recipient_name = re.sub(r'[.,;!?]+$', '', recipient_name)

                        message_content = msg_single_match.group(2).strip()







        if recipient_name:

            recipient_name = recipient_name.strip()

        if message_content:

            message_content = message_content.strip()



        print(f"  📬 Parsed Draft Message: To '{recipient_name}', Content: '{message_content}'")



        if not recipient_name or not message_content:

            return ("I'm not sure who to send the message to or what the message should say. "

                    "Please try 'Send \"Hello\" to John' or 'Text Jane \"Meeting at 3pm\"'.")





        from integrations.imessage_interface import imessage_interface



        print(f"  📬 Draft Message Request: To '{recipient_name}', Content: '{message_content}'")

        buddy_names = imessage_interface.get_buddy_list()

        if not buddy_names:

            return "❌ Sorry, I couldn't retrieve your contact list. Make sure you have contacts in Messages."



        print(f"  👥 Available buddies: {buddy_names}")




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




            success = imessage_interface.send_message(message_content, matched_buddy)

            if success:

                return f"✅ I've sent your message to {matched_buddy}."

            else:

                return f"❌ Sorry, I couldn't send the message to {matched_buddy}. There was an error."



        return f"Sorry, I couldn't identify the recipient '{recipient_name}'."



    def process_incoming_message(self, message, sender, timestamp):

        """Process incoming iMessage and generate appropriate response"""

        


        if self._is_activation_request(message):

            self._add_allowed_user(sender)

            return f"Hey there! 🌟 I'm SAM, your digital best friend. I've been activated for you now! Feel free to chat with me anytime. What's on your mind today?"

        


        if not self._is_user_allowed(sender):

            return None





        pending_action = context_manager.get_user_state(sender, 'pending_action')

        if pending_action:

            print(f"  🔄 User {sender} has pending action: {pending_action}")

            if pending_action == 'setting_reminder':




                reminder_data = context_manager.get_user_state(sender, 'reminder_data', {})

                print(f"  📝 Passing follow-up for reminder setup: {message}")



                

                response = reminder_manager.handle_reminder_followup(message, sender, timestamp, reminder_data)

                


                context_manager.clear_user_state(sender, 'pending_action')

                context_manager.clear_user_state(sender, 'reminder_data')

                

                return response









        intent = self.intent_classifier.classify_intent(message)

        print(f"🎯 Intent classified as: {intent}")




        if intent == 'help':

            return self._get_help_message()



        elif intent == 'memory_management':

            return self._handle_memory_request(message, sender)

        

        elif intent == 'hotel_booking':

            print(f"  🏨 Routing hotel booking request for user {sender} to CDP service.")



            return handle_booking_request(message, sender, context_manager.user_contexts)

    

        elif intent == 'web_search':


            search_query = web_search.extract_search_query(message)

            if search_query:


                from integrations.imessage_interface import imessage_interface

                notification_msg = f"🔍 Searching the web for '{search_query}'... (this might take a moment)"

                imessage_interface.send_message(notification_msg, sender)

                print(f"🔔 Sent search notification to {sender}")




            response = web_search.handle_search_request(message)

            return response



        elif intent == 'analytics':

            return analytics.get_user_analytics(sender)



        elif intent == 'reminder_management':



            response = reminder_manager.handle_reminder_request(message, sender, timestamp)



            return response




        elif intent == 'time_query':


            print(f"  🎯 DEBUG: Handling time_query intent.")

            print(f"  🎯 DEBUG: Raw timestamp received by process_incoming_message: {timestamp} (type: {type(timestamp)})")





            timestamp_str = None

            if timestamp:

                if isinstance(timestamp, datetime.datetime):

                    try:

                        timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")


                        print(f"  🔄 DEBUG: Converted datetime to string: {timestamp_str}")


                    except Exception as e:

                        print(f"  ⚠️ DEBUG: Error converting datetime timestamp: {e}")

                elif isinstance(timestamp, str):

                    if timestamp not in ['Unknown time', 'None']:

                        timestamp_str = timestamp


                        print(f"  ✅ DEBUG: Using existing valid string timestamp: {timestamp_str}")


                    else:

                        print(f"  ⚠️ DEBUG: Received string timestamp is invalid: '{timestamp}'")

                else:

                    print(f"  ⚠️ DEBUG: Received timestamp is unexpected type: {type(timestamp)}")

            else:

                print(f"  ⚠️ DEBUG: No timestamp received (it is None).")




            print(f"  📤 DEBUG: Calling handle_time_query with message_timestamp: '{timestamp_str}'")




            response = handle_time_query(message, timestamp_str)


            print(f"  📥 DEBUG: handle_time_query returned: '{response}'")


            return response



        elif intent == 'date_query':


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




        elif intent == 'draft_message':

            return self._handle_draft_message_request(message, sender)




        elif intent == 'special_command':

            return self._handle_special_command(message, sender)




        response = self.assistant.get_response(message, sender, timestamp)




        cleaned_response = self._clean_response_formatting(response)

        return cleaned_response



    def _clean_response_formatting(self, response):

        """Clean up markdown formatting from LLM responses"""

        if not response:

            return response




        cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', response)




        cleaned = re.sub(r'(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)', r'\1', cleaned)

        cleaned = re.sub(r'(?<!_)_(?!_)(.*?)(?<!_)_(?!_)', r'\1', cleaned)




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



            pass




















        if response_text:

            print(f"  🤖 Assistant's reaction response: {response_text}")

            return response_text

        else:

            print(f"  🤖 No specific response generated for reaction '{emoji}'.")

            return None



    def _handle_memory_request(self, message, user_id):

        """Handle memory management requests by storing facts in ContextManager"""



        message_lower = message.lower().strip()




        memory_triggers = [

            "remember that ",

            "you should know ",

            "keep in mind ",

            "just so you know, "

        ]



        fact_to_remember = None

        for trigger in memory_triggers:

            if message_lower.startswith(trigger):


                fact_to_remember = message[len(trigger):].strip()

                break



        if fact_to_remember:
















            import uuid

            fact_key = f"fact_{uuid.uuid4().hex[:8]}"

            context_manager.update_user_context(user_id, fact_key, fact_to_remember)



            return f"Got it! I've remembered: '{fact_to_remember}'. I'll keep that in mind for our chats. 😊"

        else:



            return f"I'm here to remember things that are important to you! Try saying something like 'Remember that I like hiking' or 'You should know my sister's name is Sarah'."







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




message_handler = MessageHandler()
