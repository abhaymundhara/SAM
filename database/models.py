"""Database models for iMessage Assistant"""



class Task:

    def __init__(self, id, user_id, description, created_at, completed=False, completed_at=None):

        self.id = id

        self.user_id = user_id

        self.description = description

        self.created_at = created_at

        self.completed = completed

        self.completed_at = completed_at



class Note:

    def __init__(self, id, user_id, content, created_at, tags=None):

        self.id = id

        self.user_id = user_id

        self.content = content

        self.created_at = created_at

        self.tags = tags or []



class Conversation:

    def __init__(self, id, user_id, message, response, timestamp):

        self.id = id

        self.user_id = user_id

        self.message = message

        self.response = response

        self.timestamp = timestamp
