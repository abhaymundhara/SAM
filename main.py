#!/usr/bin/env python3
"""
iMessage Assistant - Your Digital Best Friend
"""

import sys
import signal
from integrations.imessage_interface import imessage_interface

def signal_handler(sig, frame):
    """Handle graceful shutdown"""
    print("\n👋 Shutting down iMessage Assistant...")
    sys.exit(0)

def main():
    """Main entry point"""
    print("🌟 Starting iMessage Assistant - Your Digital Best Friend!")
    print("========================================================")
    print("I'm now listening for messages and ready to be your ride-or-die friend!")
    print("Press Ctrl+C to stop the assistant")
    print()
    
    # Set up signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    
    # Start monitoring messages
    imessage_interface.monitor_messages_and_reactions()

if __name__ == "__main__":
    main()