import json
from datetime import datetime, timedelta
from pathlib import Path
from config.settings import BASE_DIR
from collections import Counter

class Analytics:
    def __init__(self):
        self.analytics_file = BASE_DIR / "data" / "analytics.json"
        self.analytics_file.parent.mkdir(exist_ok=True)
        self.analytics_data = self._load_analytics()
    
    def _load_analytics(self):
        """Load analytics data from file"""
        if self.analytics_file.exists():
            try:
                with open(self.analytics_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_analytics(self):
        """Save analytics data to file"""
        try:
            with open(self.analytics_file, 'w') as f:
                json.dump(self.analytics_data, f, indent=2, default=str)
        except Exception as e:
            print(f"Error saving analytics: {e}")
    
    def log_interaction(self, user_id, message, response, intent):
        """Log user interaction for analytics"""
        if user_id not in self.analytics_data:
            self.analytics_data[user_id] = {
                "total_interactions": 0,
                "intents": {},
                "messages": [],
                "first_interaction": datetime.now().isoformat(),
                "last_interaction": datetime.now().isoformat()
            }
        
        user_data = self.analytics_data[user_id]
        user_data["total_interactions"] += 1
        user_data["last_interaction"] = datetime.now().isoformat()
        
        # Track intent frequency
        if intent not in user_data["intents"]:
            user_data["intents"][intent] = 0
        user_data["intents"][intent] += 1
        
        # Store recent messages (limit to 50)
        user_data["messages"].append({
            "message": message,
            "response": response,
            "intent": intent,
            "timestamp": datetime.now().isoformat()
        })
        
        if len(user_data["messages"]) > 50:
            user_data["messages"] = user_data["messages"][-50:]
        
        self._save_analytics()
    
    def get_user_analytics(self, user_id):
        """Get analytics about user's interaction with assistant"""
        if user_id not in self.analytics_data:
            return "I don't have enough data about your interactions yet! Chat with me more and I'll be able to give you insights."
        
        user_data = self.analytics_data[user_id]
        
        total_interactions = user_data["total_interactions"]
        first_interaction = datetime.fromisoformat(user_data["first_interaction"])
        days_active = (datetime.now() - first_interaction).days or 1
        interactions_per_day = round(total_interactions / days_active, 1)
        
        # Most common intents
        intents = user_data["intents"]
        if intents:
            most_common_intent = max(intents, key=intents.get)
            most_common_count = intents[most_common_intent]
        else:
            most_common_intent = "conversation"
            most_common_count = 0
        
        # Recent activity
        last_interaction = datetime.fromisoformat(user_data["last_interaction"])
        hours_since_last = (datetime.now() - last_interaction).total_seconds() / 3600
        
        analytics_report = [
            "📊 Your Interaction Stats:",
            f"• Total messages: {total_interactions}",
            f"• Active for: {days_active} days",
            f"• Avg messages per day: {interactions_per_day}",
            f"• Most used feature: {most_common_intent} ({most_common_count} times)"
        ]
        
        if hours_since_last < 1:
            analytics_report.append("• Last active: Just now")
        elif hours_since_last < 24:
            analytics_report.append(f"• Last active: {int(hours_since_last)} hours ago")
        else:
            days_since_last = int(hours_since_last / 24)
            analytics_report.append(f"• Last active: {days_since_last} days ago")
        
        # Favorite topics (from recent messages)
        topics = self._extract_topics(user_data["messages"])
        if topics:
            analytics_report.append(f"• Recent topics: {', '.join(list(topics)[:3])}")
        
        return "\n".join(analytics_report)
    
    def get_weekly_report(self, user_id):
        """Generate weekly interaction report"""
        if user_id not in self.analytics_data:
            return "I don't have enough data for a weekly report yet! Keep chatting with me and check back later."
        
        user_data = self.analytics_data[user_id]
        
        # Filter messages from last 7 days
        week_ago = datetime.now() - timedelta(days=7)
        recent_messages = [
            msg for msg in user_data["messages"]
            if datetime.fromisoformat(msg["timestamp"]) > week_ago
        ]
        
        if not recent_messages:
            return "No activity in the last week! 😢 Come chat with me!"
        
        # Calculate stats
        total_messages = len(recent_messages)
        unique_intents = len(set(msg["intent"] for msg in recent_messages))
        
        # Intent breakdown
        intent_counts = Counter(msg["intent"] for msg in recent_messages)
        top_intents = intent_counts.most_common(3)
        
        # Most active day
        day_counts = Counter(
            datetime.fromisoformat(msg["timestamp"]).strftime("%A")
            for msg in recent_messages
        )
        most_active_day = day_counts.most_common(1)[0] if day_counts else ("Unknown", 0)
        
        # Time of day analysis
        hour_counts = Counter(
            datetime.fromisoformat(msg["timestamp"]).hour
            for msg in recent_messages
        )
        peak_hours = [f"{hour}:00" for hour, _ in hour_counts.most_common(3)]
        
        report = [
            "📅 Weekly Report:",
            f"• Messages exchanged: {total_messages}",
            f"• Different features used: {unique_intents}",
            f"• Most active day: {most_active_day[0]} ({most_active_day[1]} messages)",
            f"• Peak hours: {', '.join(peak_hours)}",
            "• Top activities:"
        ]
        
        for intent, count in top_intents:
            report.append(f"  • {intent}: {count} times")
        
        return "\n".join(report)
    
    def get_mood_insights(self, user_id):
        """Provide mood and behavior insights"""
        if user_id not in self.analytics_data:
            return "I'm still learning about your communication style! Keep chatting and I'll have more insights soon."
        
        user_data = self.analytics_data[user_id]
        recent_messages = user_data["messages"][-20:]  # Last 20 messages
        
        if len(recent_messages) < 5:
            return "I need a bit more conversation to understand your patterns! Let's chat more."
        
        # Analyze communication patterns
        avg_message_length = sum(len(msg["message"]) for msg in recent_messages) / len(recent_messages)
        
        # Check for positive/negative words (simple sentiment)
        positive_words = ['happy', 'great', 'love', 'awesome', 'amazing', 'fantastic', 'excited', 'good']
        negative_words = ['sad', 'angry', 'frustrated', 'annoyed', 'bad', 'terrible', 'hate', 'upset']
        
        positive_count = 0
        negative_count = 0
        
        for msg in recent_messages:
            message_lower = msg["message"].lower()
            positive_count += sum(1 for word in positive_words if word in message_lower)
            negative_count += sum(1 for word in negative_words if word in message_lower)
        
        insights = ["😊 Communication Insights:"]
        
        if avg_message_length > 50:
            insights.append("• You tend to write detailed messages - I love that you share so much with me!")
        elif avg_message_length > 20:
            insights.append("• You write medium-length messages - nice balance of detail and brevity!")
        else:
            insights.append("• You prefer short, sweet messages - efficiency is your style!")
        
        if positive_count > negative_count:
            insights.append("• Your recent messages have a positive tone - it's great to see you in good spirits!")
        elif negative_count > positive_count:
            insights.append("• I've noticed some challenging emotions in your recent messages - I'm here for you!")
        else:
            insights.append("• Your tone seems balanced lately - steady as she goes!")
        
        # Activity patterns
        last_message_time = datetime.fromisoformat(recent_messages[-1]["timestamp"])
        hours_since_last = (datetime.now() - last_message_time).total_seconds() / 3600
        
        if hours_since_last < 2:
            insights.append("• You've been very active lately - I'm enjoying our frequent chats!")
        elif hours_since_last > 24:
            insights.append("• It's been a while since we last chatted - I've missed you!")
        
        return "\n".join(insights)
    
    def _extract_topics(self, messages):
        """Extract common topics from messages"""
        # Simple keyword extraction - could be enhanced with NLP
        common_words = [
            'work', 'family', 'friends', 'fun', 'weather', 'news', 'sports', 'music',
            'movies', 'food', 'travel', 'health', 'money', 'time', 'day', 'week',
            'help', 'question', 'problem', 'idea', 'plan', 'schedule'
        ]
        
        topics = set()
        for msg in messages[-10:]:  # Last 10 messages
            message_lower = msg["message"].lower()
            for word in common_words:
                if word in message_lower:
                    topics.add(word)
        
        return topics

# Global analytics instance
analytics = Analytics()

# Convenience function for module-level access
def get_user_analytics(user_id):
    return analytics.get_user_analytics(user_id)