import json
import os
from datetime import datetime
from config.settings import BASE_DIR

class ContextManager:
    def __init__(self):
        self.context_file = BASE_DIR / "data" / "user_context.json"
        self.context_file.parent.mkdir(exist_ok=True)
        self.user_contexts = self._load_contexts()
    
    def _load_contexts(self):
        """Load user contexts from file"""
        if self.context_file.exists():
            try:
                with open(self.context_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_contexts(self):
        """Save user contexts to file"""
        try:
            with open(self.context_file, 'w') as f:
                json.dump(self.user_contexts, f, indent=2)
        except:
            pass  # Fail silently
    
    def get_user_context(self, user_id):
        """Get context for a specific user"""
        return self.user_contexts.get(user_id, {})
    
    def update_user_context(self, user_id, key, value):
        """Update user context"""
        if user_id not in self.user_contexts:
            self.user_contexts[user_id] = {}
        
        self.user_contexts[user_id][key] = value
        self.user_contexts[user_id]['last_updated'] = datetime.now().isoformat()
        self._save_contexts()
    
    def get_user_preference(self, user_id, preference_key, default=None):
        """Get user preference"""
        user_context = self.get_user_context(user_id)
        preferences = user_context.get('preferences', {})
        return preferences.get(preference_key, default)
    
    def set_user_preference(self, user_id, preference_key, value):
        """Set user preference"""
        user_context = self.get_user_context(user_id)
        if 'preferences' not in user_context:
            user_context['preferences'] = {}
        
        user_context['preferences'][preference_key] = value
        self.update_user_context(user_id, 'preferences', user_context['preferences'])

    def set_user_state(self, user_id, state_key, state_data):
        """Set a temporary state for a user (e.g., pending actions)."""
        self.update_user_context(user_id, f"_state_{state_key}", state_data)

    def get_user_state(self, user_id, state_key, default=None):
        """Get a temporary state for a user."""
        user_context = self.get_user_context(user_id)
        return user_context.get(f"_state_{state_key}", default)

    def clear_user_state(self, user_id, state_key):
        """Clear a temporary state for a user."""
        user_context = self.get_user_context(user_id)
        state_full_key = f"_state_{state_key}"
        if state_full_key in user_context:
            del user_context[state_full_key]
            self.update_user_context(user_id, '_dummy_update', user_context.get('_dummy_update', '')) # Trigger save
            # Or call _save_contexts if accessible, or force an update of any key
            # A cleaner way is to have a dedicated method in ContextManager to remove keys
            # For now, this workaround updates a dummy key to trigger the save mechanism.
            # Ideally, add a remove_user_context_key method to ContextManager.

# Global context manager instance
context_manager = ContextManager()