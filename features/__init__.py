"""Features package for iMessage Assistant"""




from .calendar_manager import calendar_manager, handle_calendar_request

from .note_taker import note_taker, handle_note_request

from .web_search import web_search, handle_search_request

from .entertainment import entertainment, handle_entertainment_request

from .analytics import analytics, get_user_analytics

from .time_manager import time_manager

from .reminder_manager import reminder_manager




__all__ = [

    'calendar_manager', 'handle_calendar_request',

    'note_taker', 'handle_note_request',

    'web_search', 'handle_search_request',

    'entertainment', 'handle_entertainment_request',

    'analytics', 'get_user_analytics',

    'time_manager',

    'reminder_manager'

]
