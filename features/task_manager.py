import re
import json
from datetime import datetime
from pathlib import Path
from config.settings import BASE_DIR
from utils.validators import InputValidator

class TaskManager:
    def __init__(self):
        self.tasks_file = BASE_DIR / "data" / "tasks.json"
        self.tasks_file.parent.mkdir(exist_ok=True)
        self.tasks = self._load_tasks()
    
    def _load_tasks(self):
        """Load tasks from file"""
        if self.tasks_file.exists():
            try:
                with open(self.tasks_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_tasks(self):
        """Save tasks to file"""
        try:
            with open(self.tasks_file, 'w') as f:
                json.dump(self.tasks, f, indent=2, default=str)
        except Exception as e:
            print(f"Error saving tasks: {e}")
    
    def handle_task_request(self, message, user_id):
        """Handle task-related requests"""
        
        if "add task" in message.lower() or "remind me to" in message.lower():
            return self.add_task_from_message(message, user_id)
        
        elif "my tasks" in message.lower():
            return self.get_user_tasks(user_id)
        
        elif "complete task" in message.lower() or "done task" in message.lower():
            return self.complete_task_from_message(message, user_id)
        
        elif "delete task" in message.lower():
            return self.delete_task_from_message(message, user_id)
        
        else:
            # Try to extract task from general message
            task_desc = self.extract_task_description(message)
            if task_desc:
                return self.add_task(user_id, task_desc)
            else:
                return "I can help you manage tasks! Try saying 'Add task: [description]' or 'What are my tasks?'"
    
    def add_task_from_message(self, message, user_id):
        """Extract and add task from message"""
        # Extract task description
        patterns = [
            r'(?:add task:|remind me to)\s*(.+)',
            r'add task\s+(.+)',
            r'remind me to\s+(.+)'
        ]
        
        for pattern in patterns:
            task_match = re.search(pattern, message, re.IGNORECASE)
            if task_match:
                task_description = task_match.group(1).strip()
                return self.add_task(user_id, task_description)
        
        return "I couldn't understand the task. Try 'Add task: [description]' or 'Remind me to [description]'"
    
    def add_task(self, user_id, description):
        """Add a new task"""
        # Validate input
        is_valid, error_msg = InputValidator.validate_task_description(description)
        if not is_valid:
            return error_msg
        
        # Initialize user tasks if not exists
        if user_id not in self.tasks:
            self.tasks[user_id] = []
        
        # Create task
        task = {
            "id": len(self.tasks[user_id]) + 1,
            "description": description,
            "created_at": datetime.now().isoformat(),
            "completed": False,
            "completed_at": None,
            "due_date": None
        }
        
        # Check for due date in description
        due_date = self.extract_due_date(description)
        if due_date:
            task["due_date"] = due_date
            # Remove due date from description
            task["description"] = re.sub(r'\bby\s+(tomorrow|today|\d{1,2}/\d{1,2}|\d{1,2}-\d{1,2})\b', '', description, flags=re.IGNORECASE).strip()
        
        self.tasks[user_id].append(task)
        self._save_tasks()
        
        due_text = f" (Due: {due_date})" if due_date else ""
        return f"✅ Task added: {task['description']}{due_text} (ID: {task['id']})"
    
    def get_user_tasks(self, user_id):
        """Get user's tasks"""
        if user_id not in self.tasks or not self.tasks[user_id]:
            return "You don't have any tasks! 🎉 Try saying 'Add task: [description]' to create one."
        
        pending_tasks = [task for task in self.tasks[user_id] if not task['completed']]
        
        if not pending_tasks:
            return "🎉 All tasks completed! You're doing great!"
        
        task_list = ["📝 Your pending tasks:"]
        for task in pending_tasks[:10]:  # Show max 10 tasks
            due_text = f" (Due: {task['due_date']})" if task.get('due_date') else ""
            task_list.append(f"• {task['description']}{due_text} (ID: {task['id']})")
        
        if len(pending_tasks) > 10:
            task_list.append(f"... and {len(pending_tasks) - 10} more tasks")
        
        return "\n".join(task_list)
    
    def complete_task_from_message(self, message, user_id):
        """Complete a task based on message"""
        # Try to extract task ID
        id_match = re.search(r'(?:complete|done) task\s*(\d+)', message, re.IGNORECASE)
        if id_match:
            task_id = int(id_match.group(1))
            return self.complete_task(user_id, task_id)
        else:
            return "Please specify which task to complete. Try 'Complete task [ID]'"
    
    def complete_task(self, user_id, task_id):
        """Mark a task as completed"""
        if user_id not in self.tasks:
            return "No tasks found for you."
        
        for task in self.tasks[user_id]:
            if task['id'] == task_id:
                if task['completed']:
                    return f"Task {task_id} is already completed!"
                
                task['completed'] = True
                task['completed_at'] = datetime.now().isoformat()
                self._save_tasks()
                return f"✅ Great job! Task '{task['description']}' (ID: {task_id}) marked as complete!"
        
        return f"Task with ID {task_id} not found."
    
    def delete_task_from_message(self, message, user_id):
        """Delete a task based on message"""
        id_match = re.search(r'delete task\s*(\d+)', message, re.IGNORECASE)
        if id_match:
            task_id = int(id_match.group(1))
            return self.delete_task(user_id, task_id)
        else:
            return "Please specify which task to delete. Try 'Delete task [ID]'"
    
    def delete_task(self, user_id, task_id):
        """Delete a task"""
        if user_id not in self.tasks:
            return "No tasks found for you."
        
        for i, task in enumerate(self.tasks[user_id]):
            if task['id'] == task_id:
                deleted_task = self.tasks[user_id].pop(i)
                # Renumber remaining tasks
                self._renumber_tasks(user_id)
                self._save_tasks()
                return f"🗑️ Task '{deleted_task['description']}' (ID: {task_id}) has been deleted."
        
        return f"Task with ID {task_id} not found."
    
    def _renumber_tasks(self, user_id):
        """Renumber tasks after deletion"""
        for i, task in enumerate(self.tasks[user_id]):
            task['id'] = i + 1
    
    def extract_task_description(self, message):
        """Extract task description from general message"""
        patterns = [
            r'i need to (.+)',
            r'i should (.+)',
            r'remember to (.+)',
            r'don\'t forget to (.+)',
            r'please (.+)',
            r'can you remind me to (.+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def extract_due_date(self, description):
        """Extract due date from task description"""
        # Simple date extraction - can be enhanced
        if "today" in description.lower():
            return datetime.now().strftime("%Y-%m-%d")
        elif "tomorrow" in description.lower():
            tomorrow = datetime.now().replace(day=datetime.now().day + 1)
            return tomorrow.strftime("%Y-%m-%d")
        else:
            # Look for date patterns MM/DD or MM-DD
            date_patterns = [
                r'\b(\d{1,2}/\d{1,2})\b',
                r'\b(\d{1,2}-\d{1,2})\b'
            ]
            for pattern in date_patterns:
                match = re.search(pattern, description)
                if match:
                    return match.group(1)
        return None

# Global task manager instance
task_manager = TaskManager()

# Convenience function for module-level access
def handle_task_request(message, user_id):
    return task_manager.handle_task_request(message, user_id)