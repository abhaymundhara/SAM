# features/intent_classifier.py
import ollama
from config.settings import OLLAMA_MODEL

class IntentClassifier:
    def __init__(self):
        self.model = OLLAMA_MODEL

    def classify_intent(self, message):
        """Classify intent using LLM with better accuracy"""
        # First, check for clear pattern matches before using LLM
        intent = self._check_pattern_matches(message)
        if intent:
            return intent

        # If no clear pattern, use LLM classification
        return self._classify_with_llm(message)

    def _check_pattern_matches(self, message):
        """Check for clear pattern matches first"""
        message_lower = message.lower().strip()

        # Help keywords (clear intent)
        if any(word in message_lower for word in ["what can you do", "help me", "help with", "what are you"]):
            return "help"

        # Special commands (clear intent)
        if message_lower in ["reset", "clear", "status", "stats"]:
            if message_lower in ["reset", "clear"]:
                return "special_command"
            else:
                return "analytics"
            
        real_time_keywords = [
            "weather", "temperature", "forecast", # Weather
            "stock", "price", "market", "trade", "invest", "shares", # Finance
            "news", "headline", "latest", # News
            "score", "match", "game", # Sports scores (though "game" is ambiguous)
            "traffic", "delay", # Traffic
            # Time queries are handled by specific intent categories, so we don't need "time", "date", "day" here
        ]
        # Question words that often indicate a search for specific current info
        question_words_for_search = ["google"]

        if (any(keyword in message_lower for keyword in real_time_keywords) and
            any(qword in message_lower for qword in question_words_for_search)) or \
            any(pattern in message_lower for pattern in ["search for", "look up"]):
            return "web_search"

        # Explicit time/date/day queries (clear intent)
        if any(phrase in message_lower for phrase in ["what time", "current time", "time is it"]):
            return "time_query"
        elif any(phrase in message_lower for phrase in ["what day", "current day", "day is it"]):
            return "day_query"
        elif any(phrase in message_lower for phrase in ["today's date", "current date", "what's today"]):
            return "date_query"

        # Reminder management (clear action keywords)
        reminder_patterns = [
            "remind me", "set reminder", "reminder to",
            "my reminders", "show reminders", "cancel reminder"
        ]
        if any(pattern in message_lower for pattern in reminder_patterns):
            return "reminder_management"

        # Analytics (clear keywords)
        analytics_patterns = ["stats", "statistics", "analytics", "report", "my activity"]
        if any(word in message_lower for word in analytics_patterns):
            return "analytics"

        # Memory management (clear keywords indicating user info storage)
        memory_patterns = ["remember that", "you should know", "keep in mind"]
        if any(pattern in message_lower for pattern in memory_patterns):
            return "memory_management"

        # Task management (clear action keywords)
        task_patterns = ["add task", "my tasks", "complete task", "finish task"]
        if any(pattern in message_lower for pattern in task_patterns):
            return "task_management"

        # No clear unambiguous pattern match found by rules
        return None
    
    

    def _classify_with_llm(self, message):
        """Classify intent using LLM as the primary nuanced classifier"""
        # --- UPDATED PROMPT ---
        prompt = f"""Classify this message into one intent category:

Message: "{message}"

Categories: conversation, web_search, task_management, memory_management, analytics, help, special_command, time_query, date_query, day_query, reminder_management, draft_message, hotel_booking

Respond with ONLY the category name:"""
        # --- END UPDATED PROMPT ---

        try:
            # --- UPDATED SYSTEM PROMPT ---
            system_prompt_content = """You are a precise intent classifier. Your sole job is to analyze the user's message and respond with the single, most appropriate intent category name from the provided list. Follow the instructions and examples exactly.

Instructions for 'web_search':
- ONLY classify as 'web_search' if the message is asking for SPECIFIC, CURRENT, or REAL-TIME information that cannot be answered from general knowledge.
- Examples of 'web_search':
    - "What is the weather in London today?"
    - "What is Apple's current stock price?"
    - "Who won the game last night?" (if referring to a very recent, specific event)
    - "What are the latest news headlines?"
    - "What time is the meeting?" (if it's a scheduled future event not in our context - though 'reminder_management' might be better if setting one up)
- Examples of NOT 'web_search' (should be 'conversation' or 'help'):
    - "What is photosynthesis?" (General knowledge)
    - "How do I bake a cake?" (General instructions)
    - "Who was Shakespeare?" (General knowledge)
    - "Why is the sky blue?" (General knowledge)
    - "Tell me a story." (Request/Conversation)
    - "I'm feeling sad." (Emotion/Conversation)
    - "What do you think about AI?" (Opinion/Conversation)

Examples:
- "Hey how are you?" -> "conversation"
- "I'm feeling sad today" -> "conversation"
- "What's up?" -> "conversation"
- "Who are you?" -> "conversation"
- "What do you know about me?" -> "conversation" # Asking the assistant about itself/user relationship
- "What is the capital of France?" -> "web_search" # Could be general knowledge, but let's say it needs current confirmation or is ambiguous enough.
- "Who is the president of the USA?" -> "web_search" # Might change, so real-time check preferred.
- "What is the weather forecast for tomorrow?" -> "web_search"
- "Define photosynthesis" -> "conversation" or "help" # General knowledge definition
- "Remember that I like pizza" -> "memory_management"
- "Add task: Buy groceries" -> "task_management"
- "Show my tasks" -> "task_management"
- "Remind me to call mom at 5pm" -> "reminder_management"
- "What time is it?" -> "time_query"
- "What day is it?" -> "day_query"
- "Today's date?" -> "date_query"
- "What can you do?" -> "help"
- "Show my stats" -> "analytics"
- "Reset conversation" -> "special_command"
- "Send 'Hi' to John" -> "draft_message"
- "in 5 minutes" -> "reminder_management"
- "book a hotel" -> "hotel_booking"
"""
            # --- END UPDATED SYSTEM PROMPT ---

            # Use a slightly higher temperature for potentially better nuance understanding,
            # but keep it low for consistency
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt_content # Use the updated prompt
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                options={
                    "temperature": 0.2, # Slightly higher for nuance, but still controlled
                    "num_predict": 15   # Short response expected
                }
            )

            intent = response['message']['content'].strip().lower()

            # --- UPDATED VALID INTENTS LIST ---
            # Validate intent is in known categories
            valid_intents = [
                'conversation', 'web_search', 'task_management',
                'memory_management', 'analytics', 'help', 'special_command',
                'time_query', 'date_query', 'day_query', 'reminder_management',
                'draft_message', "hotel_booking"
            ]
            # --- END UPDATED VALID INTENTS LIST ---

            if intent in valid_intents:
                return intent
            else:
                print(f"LLM returned invalid intent: '{intent}'. Defaulting to 'conversation'.")
                return 'conversation'  # Default fallback for invalid LLM output

        except Exception as e:
            print(f"Intent classification error: {e}")
            return 'conversation'  # Safe fallback if LLM fails

# Global intent classifier instance
intent_classifier = IntentClassifier()