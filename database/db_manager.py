import sqlite3
import json
from datetime import datetime
from config.settings import BASE_DIR

class DatabaseManager:
    def __init__(self):
        self.db_path = BASE_DIR / "data" / "assistant.db"
        self.db_path.parent.mkdir(exist_ok=True)
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Tasks table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed BOOLEAN DEFAULT FALSE,
                completed_at TIMESTAMP NULL
            )
        ''')
        
        # Notes table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                tags TEXT
            )
        ''')
        
        # Conversation history table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                message TEXT NOT NULL,
                response TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_task(self, user_id, description):
        """Add a new task"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO tasks (user_id, description) VALUES (?, ?)",
            (user_id, description)
        )
        task_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return task_id
    
    def get_user_tasks(self, user_id, completed=False):
        """Get user tasks"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, description, created_at, completed, completed_at FROM tasks WHERE user_id = ? AND completed = ? ORDER BY created_at DESC",
            (user_id, completed)
        )
        tasks = cursor.fetchall()
        conn.close()
        return tasks
    
    def complete_task(self, task_id, user_id):
        """Mark task as completed"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE tasks SET completed = TRUE, completed_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (task_id, user_id)
        )
        conn.commit()
        conn.close()
    
    def add_note(self, user_id, content, tags=None):
        """Add a new note"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO notes (user_id, content, tags) VALUES (?, ?, ?)",
            (user_id, content, json.dumps(tags) if tags else None)
        )
        note_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return note_id
    
    def get_user_notes(self, user_id):
        """Get user notes"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, content, created_at, tags FROM notes WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,)
        )
        notes = cursor.fetchall()
        conn.close()
        return notes

# Global database manager instance
db_manager = DatabaseManager()