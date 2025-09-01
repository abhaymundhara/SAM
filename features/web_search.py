# features/web_search.py
import re
import json
import subprocess
import time
from pathlib import Path

class WebSearch:
    def __init__(self):
        self.search_cache = {}
        self.cache_timeout = 300  # 5 minutes
        # Path to the Node.js script
        self.node_script_path = Path(__file__).parent.parent / "simple_web_search.js"
        # Flag to prevent recursion within perform_web_search
        self._is_searching = False

    def handle_search_request(self, message):
        """Handle web search requests"""
        # Extract search query from the message
        query = self.extract_search_query(message)
        if not query:
            return "I can search the web for you! Try saying 'Search for [query]' or 'Look up [topic]'"

        # Check cache first
        cached_result = self.get_cached_result(query)
        if cached_result:
            print(f"  📦 Using cached result for: '{query}'")
            return cached_result

        # Perform the web search by calling the Node.js script
        result = self.perform_web_search(query)

        # Cache the result
        if result:
            self.cache_result(query, result)

        return result

    def extract_search_query(self, message):
        """Extract search query from message"""
        message_lower = message.lower().strip()
        
        # Common search command patterns
        search_patterns = [
            r'search for\s+(.+)',
            r'look up\s+(.+)',
            r'find\s+(.+)',
            r'google\s+(.+)',
            r'what is\s+(.+)',
            r'who is\s+(.+)',
            r'(?<!how )to\s+(.+)',
            r'price of\s+(.+)',
            r'stock price of\s+(.+)',
            r'current price of\s+(.+)',
            r'what.*\bprice\b.*\b(.+)\b', # "what is the price of ..."
        ]
        
        for pattern in search_patterns:
            query_match = re.search(pattern, message_lower)
            if query_match:
                query = query_match.group(1).strip()
                # Basic cleanup
                query = re.sub(r'^(what is|what are|who is|who are|tell me about|tell me)\s+', '', query, flags=re.IGNORECASE)
                query = re.sub(r'\?$', '', query).strip()
                return query
        
        # If no pattern matches, treat the whole message (minus "Hey SAM") as a potential query
        cleaned_message = re.sub(r'^(hey\s+sam[,\.]?\s*)', '', message, flags=re.IGNORECASE)
        cleaned_message = re.sub(r'^(can you|could you|would you|please)\s+', '', cleaned_message, flags=re.IGNORECASE)
        cleaned_message = re.sub(r'\?$', '', cleaned_message).strip()
        
        # Only return it as a query if it's not too short and doesn't look like a greeting
        if len(cleaned_message) > 3 and not cleaned_message.lower() in ['hi', 'hello', 'hey']:
            return cleaned_message
            
        return None

    def get_cached_result(self, query):
        """Get cached search result if still valid"""
        if query in self.search_cache:
            cached_item = self.search_cache[query]
            if time.time() - cached_item['timestamp'] < self.cache_timeout:
                return cached_item['result']
            else:
                # Remove expired cache entry
                del self.search_cache[query]
        return None

    def cache_result(self, query, result):
        """Cache search result"""
        self.search_cache[query] = {
            'result': result,
            'timestamp': time.time()
        }

    def perform_web_search(self, query):
        """Perform web search by calling the Node.js script"""
        # Prevent recursion: if already searching, don't call again
        if self._is_searching:
            print(f"  ⚠️ Preventing recursion in web search for: '{query}'")
            return self.handle_general_query(query) # Fallback directly
            
        self._is_searching = True # Set flag
        try:
            print(f"  🔍 Initiating web search for: '{query}' using Node.js script")
            
            # Call the Node.js script
            result = subprocess.run(
                ['node', str(self.node_script_path), query, "3"], # Limit to 3 results
                capture_output=True,
                text=True,
                timeout=15 # Timeout after 15 seconds
            )
            
            if result.returncode == 0:
                # Parse the JSON output from the Node.js script
                output = result.stdout.strip()
                if output:
                    try:
                        search_results = json.loads(output)
                        if 'error' in search_results:
                            error_msg = search_results['error']
                            print(f"  ⚠️ Node.js script error: {error_msg}")
                            if "429" in str(error_msg): # Check for rate limiting
                                return "❌ Sorry, I'm being rate-limited by the search service. Please try your search again in a little while."
                            return self.handle_general_query(query)
                        
                        if search_results and isinstance(search_results, list) and len(search_results) > 0:
                            # Format the results into a response
                            response_parts = [f"🔍 Search results for '{query}':"]
                            for i, result in enumerate(search_results[:3], 1): # Limit to top 3
                                title = result.get('title', 'No title')
                                url = result.get('url', 'No URL')
                                description = result.get('description', 'No description')
                                # Truncate long descriptions
                                if len(description) > 100:
                                    description = description[:100] + "..."
                                response_parts.append(f"{i}. **{title}**\n   {description}\n   (From: {url[:50]}...)")
                            
                            return "\n".join(response_parts)
                        else:
                            print(f"  ⚠️ Node.js script returned empty or invalid results")
                            return self.handle_general_query(query)
                    except json.JSONDecodeError:
                        print(f"  ⚠️ Failed to parse JSON from Node.js script: {output}")
                        return self.handle_general_query(query)
                else:
                    print(f"  ⚠️ Node.js script returned empty output")
                    return self.handle_general_query(query)
            else:
                stderr_output = result.stderr.strip()
                print(f"  ❌ Node.js script failed with return code {result.returncode}: {stderr_output}")
                if "429" in stderr_output:
                     return "❌ Sorry, I'm being rate-limited by the search service. Please try your search again in a little while."
                return self.handle_general_query(query)

        except subprocess.TimeoutExpired:
            print(f"  ⏰ Node.js script timed out")
            return "Sorry, the web search took too long. Please try again."
        except FileNotFoundError:
            print(f"  ❌ Node.js script not found at {self.node_script_path}")
            return "Web search functionality is not properly configured. Please check the setup."
        except Exception as e:
            print(f"  ❌ Web search error: {e}")
            return self.handle_general_query(query)
        finally:
            # Always reset the flag when done, even if an error occurred
            self._is_searching = False

    # --- Keep the specific query handlers (weather, finance, etc.) ---
    def handle_financial_query(self, query):
        """Handle financial/stock related queries"""
        result = self.perform_web_search(query)
        if result and not result.startswith(("❌", "Sorry", "Web search")): # Check if it's a real result
            return f"💰 {result}"
        return f"💰 I searched for financial information about '{query}'. For real-time data, check financial news websites or apps."

    def handle_weather_query(self, query):
        """Handle weather related queries"""
        result = self.perform_web_search(query)
        if result and not result.startswith(("❌", "Sorry", "Web search")):
            return f"🌤️ {result}"
        return f"🌤️ I searched for weather information for '{query}'. For current forecasts, check a weather app."

    def handle_news_query(self, query):
        """Handle news related queries"""
        result = self.perform_web_search(query)
        if result and not result.startswith(("❌", "Sorry", "Web search")):
            return f"📰 {result}"
        return f"📰 I searched for recent news about '{query}'. For latest headlines, check news websites."

    def handle_general_query(self, query):
        """Handle general knowledge queries with real search"""
        result = self.perform_web_search(query)
        if result and not result.startswith(("❌", "Sorry", "Web search")):
            return result
        return (f"🔍 I tried searching for information about '{query}' but couldn't retrieve specific results right now. "
                f"In a full implementation with reliable web search, I would provide current information. "
                f"Is there something specific about {query} you'd like to discuss?")

# Global web search instance
web_search = WebSearch()

# Convenience function for module-level access
def handle_search_request(message):
    return web_search.handle_search_request(message)

def extract_search_query(message):
    return web_search.extract_search_query(message)

def perform_web_search(query):
    return web_search.perform_web_search(query)
