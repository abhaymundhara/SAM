import re
from datetime import datetime

class InputValidator:
    @staticmethod
    def validate_task_description(description):
        """Validate task description"""
        if not description or not description.strip():
            return False, "Task description cannot be empty"
        if len(description.strip()) < 3:
            return False, "Task description must be at least 3 characters"
        return True, ""
    
    @staticmethod
    def validate_note_content(content):
        """Validate note content"""
        if not content or not content.strip():
            return False, "Note content cannot be empty"
        return True, ""
    
    @staticmethod
    def validate_search_query(query):
        """Validate search query"""
        if not query or not query.strip():
            return False, "Search query cannot be empty"
        if len(query.strip()) < 2:
            return False, "Search query must be at least 2 characters"
        return True, ""
    
    @staticmethod
    def sanitize_input(text):
        """Sanitize user input"""
        # Remove potentially dangerous characters
        sanitized = re.sub(r'[<>]', '', text)
        return sanitized.strip()