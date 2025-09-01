import re
import random
import json
from datetime import datetime
from pathlib import Path
from config.settings import BASE_DIR

class Entertainment:
    def __init__(self):
        self.jokes_file = BASE_DIR / "data" / "jokes.json"
        self.trivia_file = BASE_DIR / "data" / "trivia.json"
        self.quotes_file = BASE_DIR / "data" / "quotes.json"
        self.games_file = BASE_DIR / "data" / "games.json"
        
        # Create data directory if it doesn't exist
        BASE_DIR.joinpath("data").mkdir(exist_ok=True)
        
        # Initialize data files if they don't exist
        self._initialize_data_files()
        
        # Load data
        self.jokes = self._load_jokes()
        self.trivia = self._load_trivia()
        self.quotes = self._load_quotes()
        self.games = self._load_games()
        
        # Game state tracking
        self.active_games = {}
    
    def _initialize_data_files(self):
        """Initialize data files with default content if they don't exist"""
        default_jokes = [
            "Why don't scientists trust atoms? Because they make up everything! 😄",
            "What do you call a fake noodle? An impasta! 🍝",
            "Why did the scarecrow win an award? Because he was outstanding in his field! 🌾",
            "What do you call a bear with no teeth? A gummy bear! 🐻",
            "Why don't eggs tell jokes? They'd crack each other up! 🥚",
            "What do you call a sleeping bull? A bulldozer! 💤",
            "Why did the math book look sad? Because it had too many problems! 📚",
            "What do you call a fish wearing a bowtie? Sofishticated! 🐟"
        ]
        
        default_trivia = [
            "Did you know? Honey never spoils. Archaeologists have found pots of honey in ancient Egyptian tombs that are over 3,000 years old and still perfectly good to eat! 🍯",
            "Fun fact: Octopuses have three hearts! Two pump blood to the gills, while the third pumps it to the rest of the body. 🐙",
            "Amazing fact: A group of flamingos is called a 'flamboyance'! How fabulous is that? 🦩",
            "Cool fact: Bananas are berries, but strawberries aren't! 🍌🍓",
            "Wild fact: A day on Venus is longer than a year on Venus!  Venus rotates so slowly that it takes 243 Earth days to complete one rotation, but it only takes 225 Earth days to orbit the Sun.",
            "Mind-blowing: There are more possible games of chess than atoms in the observable universe! ♟️",
            "Crazy fact: A jiffy is an actual unit of time: 1/100th of a second! ⚡"
        ]
        
        default_quotes = [
            "Believe you can and you're halfway there. - Theodore Roosevelt 💪",
            "The only way to do great work is to love what you do. - Steve Jobs ❤️",
            "In the middle of difficulty lies opportunity. - Albert Einstein 🌟",
            "Success is not final, failure is not fatal: it is the courage to continue that counts. - Winston Churchill 💪",
            "The future belongs to those who believe in the beauty of their dreams. - Eleanor Roosevelt 🌈",
            "It does not matter how slowly you go as long as you do not stop. - Confucius 🐢",
            "The only impossible journey is the one you never begin. - Tony Robbins 🚀"
        ]
        
        default_games = {
            "riddles": [
                {"question": "What has keys but can't open locks?", "answer": "A piano"},
                {"question": "What gets wetter the more it dries?", "answer": "A towel"},
                {"question": "What has a face and two hands but no arms or legs?", "answer": "A clock"}
            ],
            "would_you_rather": [
                "Would you rather fight one horse-sized duck or 100 duck-sized horses?",
                "Would you rather always have to say everything on your mind or never speak again?",
                "Would you rather be able to talk to animals or speak all human languages?"
            ],
            "truth_or_dare": {
                "truth": [
                    "What's the most embarrassing thing that's happened to you?",
                    "What's your biggest fear?",
                    "What's something you're proud of that nobody knows about?"
                ],
                "dare": [
                    "Send a funny message to the last person you texted",
                    "Do your best impression of someone famous",
                    "Tell me an embarrassing fact about yourself"
                ]
            }
        }
        
        # Save default data if files don't exist
        if not self.jokes_file.exists():
            with open(self.jokes_file, 'w') as f:
                json.dump(default_jokes, f, indent=2)
        
        if not self.trivia_file.exists():
            with open(self.trivia_file, 'w') as f:
                json.dump(default_trivia, f, indent=2)
        
        if not self.quotes_file.exists():
            with open(self.quotes_file, 'w') as f:
                json.dump(default_quotes, f, indent=2)
        
        if not self.games_file.exists():
            with open(self.games_file, 'w') as f:
                json.dump(default_games, f, indent=2)
    
    def _load_jokes(self):
        """Load jokes from file"""
        try:
            with open(self.jokes_file, 'r') as f:
                return json.load(f)
        except:
            return []
    
    def _load_trivia(self):
        """Load trivia from file"""
        try:
            with open(self.trivia_file, 'r') as f:
                return json.load(f)
        except:
            return []
    
    def _load_quotes(self):
        """Load quotes from file"""
        try:
            with open(self.quotes_file, 'r') as f:
                return json.load(f)
        except:
            return []
    
    def _load_games(self):
        """Load games from file"""
        try:
            with open(self.games_file, 'r') as f:
                return json.load(f)
        except:
            return {}
    
    def handle_entertainment_request(self, message):
        """Handle entertainment requests"""
        message_lower = message.lower()
        
        if "joke" in message_lower:
            return self.tell_joke()
        elif "trivia" in message_lower or "fact" in message_lower:
            return self.get_trivia()
        elif "quote" in message_lower or "inspire" in message_lower:
            return self.get_inspirational_quote()
        elif "riddle" in message_lower:
            return self.start_riddle_game()
        elif "would you rather" in message_lower:
            return self.get_would_you_rather()
        elif "truth or dare" in message_lower:
            return self.get_truth_or_dare(message_lower)
        elif "game" in message_lower:
            return self.suggest_game()
        else:
            return "I can tell jokes, share trivia, give quotes, and play games! What would you like to do? 😊"
    
    def tell_joke(self):
        """Tell a random joke"""
        if not self.jokes:
            return "I'm all out of jokes! 😅 Want to hear a fun fact instead?"
        
        return random.choice(self.jokes)
    
    def get_trivia(self):
        """Get a random trivia fact"""
        if not self.trivia:
            return "I don't have any trivia right now! 🤔 Want to hear a joke instead?"
        
        return random.choice(self.trivia)
    
    def get_inspirational_quote(self):
        """Get an inspirational quote"""
        if not self.quotes:
            return "I'm feeling a bit uninspired today! 😅 Want to hear something funny instead?"
        
        return random.choice(self.quotes)
    
    def start_riddle_game(self):
        """Start a riddle game"""
        if not self.games.get('riddles'):
            return "I don't have any riddles ready! 😅 Want to try something else?"
        
        riddle = random.choice(self.games['riddles'])
        return f"🧩 Here's a riddle for you:\n\n{riddle['question']}\n\nReply with your answer when you're ready!"
    
    def get_would_you_rather(self):
        """Get a 'would you rather' question"""
        if not self.games.get('would_you_rather'):
            return "I'm fresh out of 'would you rather' questions! 😅 Want to try a riddle instead?"
        
        return f"🤔 Would you rather: {random.choice(self.games['would_you_rather'])}"
    
    def get_truth_or_dare(self, message):
        """Get truth or dare question"""
        if not self.games.get('truth_or_dare'):
            return "Truth or dare questions are missing! 😅 Let's try something else!"
        
        if "truth" in message:
            question = random.choice(self.games['truth_or_dare']['truth'])
            return f"🤫 Truth question: {question}"
        elif "dare" in message:
            challenge = random.choice(self.games['truth_or_dare']['dare'])
            return f"😈 Dare challenge: {challenge}"
        else:
            # Random choice
            choice = random.choice(['truth', 'dare'])
            question = random.choice(self.games['truth_or_dare'][choice])
            return f"🎲 I choose {choice.upper()} for you: {question}"
    
    def suggest_game(self):
        """Suggest a game to play"""
        games = [
            "Let's play 20 questions! Think of something and I'll try to guess it.",
            "How about we play riddles? I'll give you one and you guess the answer!",
            "Want to play 'Would you rather'? I'll give you a tough choice to make!",
            "Let's play truth or dare! You can choose truth or dare, or I'll pick for you.",
            "We could play a word association game! I'll say a word and you say the first thing that comes to mind."
        ]
        
        return random.choice(games)
    
    def check_riddle_answer(self, user_answer, expected_answer):
        """Check if riddle answer is correct"""
        # Simple comparison - could be enhanced with fuzzy matching
        user_answer_clean = re.sub(r'[^\w\s]', '', user_answer.lower()).strip()
        expected_answer_clean = re.sub(r'[^\w\s]', '', expected_answer.lower()).strip()
        
        if user_answer_clean == expected_answer_clean:
            return "🎉 Correct! Great job solving that riddle!"
        else:
            return f"😅 Not quite! The answer was: {expected_answer}"

# Global entertainment instance
entertainment = Entertainment()

# Convenience function for module-level access
def handle_entertainment_request(message):
    return entertainment.handle_entertainment_request(message)