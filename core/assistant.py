

import ollama

import json

import re

import datetime

from pathlib import Path

from config.settings import PROMPT_FILE, OLLAMA_MODEL



class BestFriendAssistant:

    def __init__(self):

        self.system_prompt = self._load_system_prompt()

        self.conversation_history = {}

        self.model = OLLAMA_MODEL


        self.temperature = 0.7

        self.max_tokens = 500

        self.pending_messages = {}



    def _load_system_prompt(self):

        """Load the system prompt from file"""

        try:

            with open(PROMPT_FILE, 'r', encoding='utf-8') as f:

                return f.read().strip()

        except FileNotFoundError:

            print(f"Warning: System prompt file {PROMPT_FILE} not found. Loading default prompt.")

            return "You are SAM, a helpful and caring AI friend."



    def get_response(self, user_message, user_id, message_timestamp=None):

        """Get response from assistant with context injection"""

        


        if user_id not in self.conversation_history:

            self.conversation_history[user_id] = []





        time_context_str = ""

        if message_timestamp and isinstance(message_timestamp, datetime.datetime):

            try:

                time_12h = message_timestamp.strftime("%-I:%M %p")

                day_name = message_timestamp.strftime("%A")

                date_str = message_timestamp.strftime("%B %-d, %Y")

                time_context_str = f"[Current context: It's {time_12h} on {day_name}, {date_str}]"

            except Exception as e:

                print(f"Error formatting time context: {e}")

                time_context_str = "[Current context: Time data unavailable]"





        full_message = f"{time_context_str} {user_message}" if time_context_str else user_message

        self.conversation_history[user_id].append({"role": "user", "content": full_message})




        messages = [{"role": "system", "content": self.system_prompt}]




        recent_history = self.conversation_history[user_id][-10:]

        messages.extend(recent_history)




        try:

            response = ollama.chat(

                model=self.model,

                messages=messages,

                options={

                    "temperature": self.temperature,

                    "num_predict": self.max_tokens

                }

            )

            assistant_reply = response['message']['content'].strip()





            split_response_parts = self._split_long_response(assistant_reply)

            



            self.conversation_history[user_id].append({"role": "assistant", "content": assistant_reply})




            if len(split_response_parts) > 1:


                immediate_response = split_response_parts[0]



                self.pending_messages[user_id] = split_response_parts[1:]

                print(f"  📩 Queued {len(split_response_parts) - 1} pending message(s) for {user_id}.")


                return self._clean_response_formatting(immediate_response)

            else:



                if user_id in self.pending_messages:

                    del self.pending_messages[user_id]

                return self._clean_response_formatting(split_response_parts[0])



        except Exception as e:

            print(f"Assistant error: {e}")

            error_msg = "Sorry, I'm having trouble responding right now. Could you try again?"

            self.conversation_history[user_id].append({"role": "assistant", "content": error_msg})


            if user_id in self.pending_messages:

                del self.pending_messages[user_id]

            return error_msg



    def _split_long_response(self, response):

        """Split long responses into shorter, natural messages"""


        response = response.strip()




        if len(response) <= 200:

            return [response]





        sentences = []

        current_sentence = ""



        i = 0

        while i < len(response):

            char = response[i]

            current_sentence += char




            if char in '.!?':


                next_char_index = i + 1

                if next_char_index < len(response):

                    next_char = response[next_char_index]


                    if next_char.isspace() or next_char in '"\'':

                        sentences.append(current_sentence.strip())

                        current_sentence = ""

                        i += 1


                        while i < len(response) and response[i].isspace():

                            i += 1

                        continue



            i += 1




        if current_sentence.strip():

            sentences.append(current_sentence.strip())




        final_sentences = []

        for sentence in sentences:

            if len(sentence) > 250:


                words = sentence.split()

                if len(words) > 1:

                    mid_point = len(words) // 2

                    part1 = " ".join(words[:mid_point]) + "..."

                    part2 = "..." + " ".join(words[mid_point:])

                    final_sentences.extend([part1, part2])

                else:

                     final_sentences.append(sentence)

            else:

                final_sentences.append(sentence)




        messages = []

        current_message = ""



        for sentence in final_sentences:

            separator = " " if current_message else ""

            test_message = current_message + separator + sentence




            if len(test_message) > 200 and current_message:

                messages.append(current_message.strip())

                current_message = sentence

            else:

                current_message = test_message




        if current_message.strip():

            messages.append(current_message.strip())




        result = [msg for msg in messages if msg]

        return result if result else [response]



    def _clean_response_formatting(self, response):

       """Clean up basic markdown formatting from LLM responses"""

       if not response:

           return response


       cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', response)


       cleaned = re.sub(r'(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)', r'\1', cleaned)

       cleaned = re.sub(r'(?<!_)_(?!_)(.*?)(?<!_)_(?!_)', r'\1', cleaned)


       cleaned = re.sub(r'`(.*?)`', r'\1', cleaned)

       return cleaned



    def has_pending_messages(self, user_id):

        """Check if a specific user has pending messages."""

        return user_id in self.pending_messages and len(self.pending_messages[user_id]) > 0



    def get_next_pending_message(self, user_id):

        """Get and remove the next pending message for a user."""

        if self.has_pending_messages(user_id):


            next_message = self.pending_messages[user_id].pop(0)


            if not self.pending_messages[user_id]:

                del self.pending_messages[user_id]

            print(f"  📤 Dequeued pending message for {user_id}. Remaining: {len(self.pending_messages.get(user_id, []))}")

            return self._clean_response_formatting(next_message)

        return None



    def clear_conversation_history(self, user_id):

        """Clear conversation history and pending messages for a user"""

        if user_id in self.conversation_history:

            self.conversation_history[user_id] = []

        if user_id in self.pending_messages:

            del self.pending_messages[user_id]




assistant = BestFriendAssistant()
