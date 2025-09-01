import re
import json
from datetime import datetime
from pathlib import Path
from config.settings import BASE_DIR
from utils.validators import InputValidator

class NoteTaker:
    def __init__(self):
        self.notes_file = BASE_DIR / "data" / "notes.json"
        self.notes_file.parent.mkdir(exist_ok=True)
        self.notes = self._load_notes()
    
    def _load_notes(self):
        """Load notes from file"""
        if self.notes_file.exists():
            try:
                with open(self.notes_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_notes(self):
        """Save notes to file"""
        try:
            with open(self.notes_file, 'w') as f:
                json.dump(self.notes, f, indent=2, default=str)
        except Exception as e:
            print(f"Error saving notes: {e}")
    
    def handle_note_request(self, message, user_id):
        """Handle note-taking requests"""
        
        if "note:" in message.lower() or "remember:" in message.lower() or "write down:" in message.lower():
            return self.add_note_from_message(message, user_id)
        
        elif "my notes" in message.lower() or "show notes" in message.lower():
            return self.get_user_notes(user_id)
        
        elif "search notes" in message.lower() or "find in notes" in message.lower():
            return self.search_notes_from_message(message, user_id)
        
        elif "delete note" in message.lower():
            return self.delete_note_from_message(message, user_id)
        
        else:
            return "I can help you take notes! Try saying 'Note: [content]' or 'What are my notes?'"
    
    def add_note_from_message(self, message, user_id):
        """Extract and add note from message"""
        # Extract note content
        patterns = [
            r'(?:note:|remember:|write down:)\s*(.+)',
            r'note\s+(.+)',
            r'remember\s+(.+)'
        ]
        
        for pattern in patterns:
            note_match = re.search(pattern, message, re.IGNORECASE)
            if note_match:
                note_content = note_match.group(1).strip()
                return self.add_note(user_id, note_content)
        
        return "I couldn't understand the note. Try 'Note: [content]' or 'Remember: [content]'"
    
    def add_note(self, user_id, content):
        """Add a new note"""
        # Validate input
        is_valid, error_msg = InputValidator.validate_note_content(content)
        if not is_valid:
            return error_msg
        
        # Initialize user notes if not exists
        if user_id not in self.notes:
            self.notes[user_id] = []
        
        # Create note
        note = {
            "id": len(self.notes[user_id]) + 1,
            "content": content,
            "created_at": datetime.now().isoformat(),
            "tags": self.extract_tags(content),
            "category": self.categorize_note(content)
        }
        
        self.notes[user_id].append(note)
        self._save_notes()
        
        return f"📝 Note saved! (ID: {note['id']})"
    
    def get_user_notes(self, user_id):
        """Get user's notes"""
        if user_id not in self.notes or not self.notes[user_id]:
            return "You don't have any notes yet! 📝 Try saying 'Note: [content]' to add one."
        
        # Sort by creation date (newest first)
        user_notes = sorted(self.notes[user_id], key=lambda x: x['created_at'], reverse=True)
        
        note_list = ["📝 Your recent notes:"]
        for note in user_notes[:10]:  # Show last 10 notes
            created_time = datetime.fromisoformat(note['created_at']).strftime("%m/%d %H:%M")
            content_preview = note['content'][:50] + "..." if len(note['content']) > 50 else note['content']
            note_list.append(f"• {content_preview} (ID: {note['id']}, {created_time})")
        
        if len(user_notes) > 10:
            note_list.append(f"... and {len(user_notes) - 10} more notes")
        
        return "\n".join(note_list)
    
    def search_notes_from_message(self, message, user_id):
        """Search notes based on message"""
        # Extract search query
        search_match = re.search(r'(?:search notes|find in notes)(?: for)?\s+(.+)', message, re.IGNORECASE)
        if search_match:
            query = search_match.group(1).strip()
            return self.search_notes(user_id, query)
        else:
            return "What would you like to search for in your notes? Try 'Search notes for [keyword]'"
    
    def search_notes(self, user_id, query):
        """Search notes by content"""
        if user_id not in self.notes or not self.notes[user_id]:
            return "You don't have any notes to search!"
        
        matching_notes = []
        query_lower = query.lower()
        
        for note in self.notes[user_id]:
            if query_lower in note['content'].lower():
                matching_notes.append(note)
        
        if not matching_notes:
            return f"No notes found containing '{query}'."
        
        note_list = [f"🔍 Found {len(matching_notes)} note(s) containing '{query}':"]
        for note in matching_notes[:5]:  # Show max 5 matches
            created_time = datetime.fromisoformat(note['created_at']).strftime("%m/%d %H:%M")
            content_preview = note['content'][:100] + "..." if len(note['content']) > 100 else note['content']
            note_list.append(f"• {content_preview} (ID: {note['id']}, {created_time})")
        
        return "\n".join(note_list)
    
    def delete_note_from_message(self, message, user_id):
        """Delete a note based on message"""
        id_match = re.search(r'delete note\s*(\d+)', message, re.IGNORECASE)
        if id_match:
            note_id = int(id_match.group(1))
            return self.delete_note(user_id, note_id)
        else:
            return "Please specify which note to delete. Try 'Delete note [ID]'"
    
    def delete_note(self, user_id, note_id):
        """Delete a note"""
        if user_id not in self.notes:
            return "No notes found for you."
        
        for i, note in enumerate(self.notes[user_id]):
            if note['id'] == note_id:
                deleted_note = self.notes[user_id].pop(i)
                # Renumber remaining notes
                self._renumber_notes(user_id)
                self._save_notes()
                return f"🗑️ Note '{deleted_note['content'][:30]}...' (ID: {note_id}) has been deleted."
        
        return f"Note with ID {note_id} not found."
    
    def _renumber_notes(self, user_id):
        """Renumber notes after deletion"""
        for i, note in enumerate(self.notes[user_id]):
            note['id'] = i + 1
    
    def extract_tags(self, content):
        """Extract tags from note content"""
        # Look for hashtags
        tags = re.findall(r'#(\w+)', content)
        return tags
    
    def categorize_note(self, content):
        """Categorize note based on content"""
        content_lower = content.lower()
        
        categories = {
            'personal': ['personal', 'private', 'me', 'myself'],
            'work': ['work', 'job', 'office', 'meeting', 'project'],
            'ideas': ['idea', 'think', 'brainstorm', 'creative'],
            'todo': ['todo', 'to-do', 'task', 'reminder'],
            'learning': ['learn', 'study', 'book', 'course', 'tutorial'],
            'finance': ['money', 'budget', 'finance', 'cost', 'price'],
            'health': ['health', 'fitness', 'doctor', 'medicine'],
            'general': []
        }
        
        for category, keywords in categories.items():
            if category == 'general' or any(keyword in content_lower for keyword in keywords):
                return category
        
        return 'general'

# Global note taker instance
note_taker = NoteTaker()

# Convenience function for module-level access
def handle_note_request(message, user_id):
    return note_taker.handle_note_request(message, user_id)