

import dateparser

import requests

import json

import os

import subprocess

import threading

import time

import re

from datetime import datetime, timedelta

from typing import Dict, Any, Optional

from config.settings import BASE_DIR





CDP_SERVER_PATH = BASE_DIR / "cdp" / "server.js"


CDP_SERVER_URL = "http://localhost:8081"

CDP_HOTELS_ENDPOINT = f"{CDP_SERVER_URL}/hotels/checkout"


CDP_REQUEST_TIMEOUT = 90


MANAGE_CDP_SUBPROCESS = True


SECURE_BOOKING_PREFIX = "https://secure.booking.com"



class HotelBookingManager:

    """Manages interaction with the external Node.js CDP hotel booking service."""



    def __init__(self):

        self.session = requests.Session()

        self.session.timeout = CDP_REQUEST_TIMEOUT

        self.cdp_process = None

        self.cdp_started = False

        self._lock = threading.Lock()

        self.max_retries = 5



    def _start_cdp_server(self):

        """Start the Node.js CDP server as a subprocess."""

        with self._lock:

            if self.cdp_started or not MANAGE_CDP_SUBPROCESS:

                return



            try:

                print(f"  🏨 Attempting to start Node.js CDP server from: {CDP_SERVER_PATH}")

                if not CDP_SERVER_PATH.exists():

                    raise FileNotFoundError(f"Node.js CDP server script not found at {CDP_SERVER_PATH}")






                env = os.environ.copy()


                self.cdp_process = subprocess.Popen(

                    ['node', str(CDP_SERVER_PATH)],

                    stdout=subprocess.PIPE,

                    stderr=subprocess.PIPE,

                    text=True,

                    cwd=CDP_SERVER_PATH.parent,

                    env=env

                )

                print(f"  🏨 Started Node.js CDP server (PID: {self.cdp_process.pid})")

                


                time.sleep(2)

                


                if self.cdp_process.poll() is not None:

                    stdout, stderr = self.cdp_process.communicate()

                    print(f"  🏨 CDP Server failed to start. Stdout: {stdout}, Stderr: {stderr}")

                    self.cdp_process = None

                    return

                

                self.cdp_started = True

                print(f"  🏨 CDP Server subprocess is running.")

                


                threading.Thread(target=self._log_cdp_output, daemon=True).start()

                

            except Exception as e:

                print(f"  🏨 Failed to start Node.js CDP server: {e}")

                self.cdp_process = None

                self.cdp_started = False



    def _log_cdp_output(self):

        """Log output from the CDP subprocess."""

        if not self.cdp_process:

            return

        try:


            for line in iter(self.cdp_process.stdout.readline, ''):

                print(f"  [CDP Server] {line.rstrip()}")


            _, stderr = self.cdp_process.communicate()

            if stderr:

                 print(f"  [CDP Server ERROR] {stderr}")

        except Exception as e:

             print(f"  🏨 Error reading CDP server output: {e}")



    def _stop_cdp_server(self):

        """Stop the Node.js CDP server subprocess."""

        with self._lock:

            if self.cdp_process and self.cdp_process.poll() is None:

                print(f"  🏨 Stopping Node.js CDP server (PID: {self.cdp_process.pid})...")

                self.cdp_process.terminate()

                try:

                    self.cdp_process.wait(timeout=5)

                    print(f"  🏨 Node.js CDP server stopped.")

                except subprocess.TimeoutExpired:

                    print(f"  🏨 Node.js CDP server did not stop gracefully, killing...")

                    self.cdp_process.kill()

                    self.cdp_process.wait()

            self.cdp_process = None

            self.cdp_started = False



    def _wait_for_cdp_ready(self, timeout=30):

        """Wait for the CDP server to be ready by polling its /health endpoint."""

        start_time = time.time()

        while time.time() - start_time < timeout:

            try:

                health_url = f"{CDP_SERVER_URL}/health"

                response = self.session.get(health_url, timeout=5)

                if response.status_code == 200 and response.json().get("ok") == True:

                    print(f"  🏨 CDP Server is ready at {CDP_SERVER_URL}")

                    return True

            except requests.exceptions.RequestException:

                pass

            except json.JSONDecodeError:

                pass

            print(f"  🏨 Waiting for CDP Server to be ready...")

            time.sleep(2)

        print(f"  🏨 CDP Server did not become ready within {timeout} seconds.")

        return False



    def _parse_booking_details(self, message: str, context_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:

        """
        Improved parsing logic to extract city, checkIn, checkOut from the message using NLP.
        Uses dateparser for flexible date parsing.
        context_data: Previously collected data for this booking attempt.
        """


        details = {

            "city": context_data.get("city") if context_data else None,

            "checkIn": context_data.get("checkIn") if context_data else None,

            "checkOut": context_data.get("checkOut") if context_data else None,

            "adults": context_data.get("adults", 2) if context_data else 2,

            "children": context_data.get("children", 0) if context_data else 0

        }

        print(f"  🏨 Initial details from context: {details}")




        if not details["city"]:

            city_match = re.search(r'(?:hotel\s+)?in\s+([A-Za-z\s]+?)(?:\s+from|\s+for|\s+on|\s+check|$)', message, re.IGNORECASE)

            if city_match:


                potential_city = city_match.group(1).strip()


                details["city"] = re.sub(r'\s+from$', '', potential_city, flags=re.IGNORECASE).strip()

                print(f"  🏨 Parsed city: '{details['city']}'")




        def _parse_single_date(date_str: str, relative_base: datetime) -> Optional[str]:

            if not date_str:

                return None

            try:


                parsed_dt = dateparser.parse(

                    date_str,

                    settings={

                        'PREFER_DATES_FROM': 'future',

                        'RELATIVE_BASE': relative_base,

                        'PREFER_DAY_OF_MONTH': 'first'

                    }

                )

                if parsed_dt:

                    return parsed_dt.strftime("%Y-%m-%d")

            except Exception as e:

                print(f"  ⚠️ Error parsing date '{date_str}': {e}")

            return None






        date_info = message.lower()


        range_patterns = [

            r"from\s+(.+?)\s+to\s+(.+?)(?:\s+|$)",

            r"between\s+(.+?)\s+and\s+(.+?)(?:\s+|$)",

            r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s*(?:to|-)\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",

        ]




        checkin_found = False

        checkout_found = False



        if not details["checkIn"] or not details["checkOut"]:

            for pattern in range_patterns:

                range_match = re.search(pattern, date_info)

                if range_match:

                    raw_checkin_str = range_match.group(1).strip()

                    raw_checkout_str = range_match.group(2).strip()

                    print(f"  🏨 Found potential date range: '{raw_checkin_str}' to '{raw_checkout_str}'")





                    base_date_for_checkin = datetime.today()

                    parsed_checkin = _parse_single_date(raw_checkin_str, base_date_for_checkin)

                    if parsed_checkin and not details["checkIn"]:

                        details["checkIn"] = parsed_checkin

                        checkin_found = True

                        print(f"  🏨 Parsed checkIn: {details['checkIn']}")

                        base_date_for_checkout = datetime.strptime(parsed_checkin, "%Y-%m-%d") + timedelta(days=1)

                    else:

                         base_date_for_checkout = base_date_for_checkin + timedelta(days=1)



                    parsed_checkout = _parse_single_date(raw_checkout_str, base_date_for_checkout)

                    if parsed_checkout and not details["checkOut"]:

                        details["checkOut"] = parsed_checkout

                        checkout_found = True

                        print(f"  🏨 Parsed checkOut: {details['checkOut']}")

                    break




        if not details["checkIn"] or not details["checkOut"]:




             potential_dates = re.findall(r'(\d{1,2}(?:st|nd|rd|th)?\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{0,4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})', message, re.IGNORECASE)

             print(f"  🏨 Potential individual dates found: {potential_dates}")

             parsed_individual_dates = []

             base_date = datetime.today()

             for pd_str in potential_dates:

                 parsed_dt_str = _parse_single_date(pd_str, base_date)

                 if parsed_dt_str:

                     parsed_individual_dates.append(parsed_dt_str)


                     base_date = datetime.strptime(parsed_dt_str, "%Y-%m-%d") + timedelta(days=1)

             print(f"  🏨 Successfully parsed individual dates: {parsed_individual_dates}")




             if not details["checkIn"] and parsed_individual_dates:

                  details["checkIn"] = parsed_individual_dates[0]

                  print(f"  🏨 Assigned first parsed date as checkIn: {details['checkIn']}")

             if not details["checkOut"] and len(parsed_individual_dates) > 1:

                  details["checkOut"] = parsed_individual_dates[1]

                  print(f"  🏨 Assigned second parsed date as checkOut: {details['checkOut']}")






        if details["adults"] == 2:

            adults_match = re.search(r'(\d+)\s*(?:adult|person|people|guest)', message, re.IGNORECASE)

            if adults_match:

                try:

                    details["adults"] = int(adults_match.group(1))

                    print(f"  🏨 Parsed adults: {details['adults']}")

                except ValueError:

                    pass



        if details["children"] == 0:

            children_match = re.search(r'(\d+)\s*(?:child|kid)', message, re.IGNORECASE)

            if children_match:

                try:

                    details["children"] = int(children_match.group(1))

                    print(f"  🏨 Parsed children: {details['children']}")

                except ValueError:

                    pass



        print(f"  🏨 Final parsed details: {details}")

        return details



    def handle_booking_request(self, message: str, user_id: str, user_context_store: Dict[str, Any]) -> str:

        """
        Handles a user's hotel booking request with improved NLP parsing and context management.
        """

        print(f"  🏨 Handling hotel booking request for user {user_id}: {message[:50]}...")




        self._start_cdp_server()

        if MANAGE_CDP_SUBPROCESS and not self._wait_for_cdp_ready():

            return "🏨 Sorry, the hotel booking service is not available right now. Please try again later."




        hotel_context_key = f"_hotel_booking_context_{user_id}"




        ongoing_request_data = user_context_store.get(hotel_context_key, {})

        print(f"  🏨 Existing context data for {user_id}: {ongoing_request_data}")




        print(f"  🏨 Parsing message for booking details (considering context)...")

        current_parsed_details = self._parse_booking_details(message, ongoing_request_data)

        print(f"  🏨 Details parsed from message: {current_parsed_details}")





        merged_details = {k: v for k, v in ongoing_request_data.items()}


        for k, v in current_parsed_details.items():

            if v is not None:

                merged_details[k] = v

        print(f"  🏨 Merged details (context + new): {merged_details}")




        city = merged_details.get("city")

        check_in = merged_details.get("checkIn")

        check_out = merged_details.get("checkOut")

        adults = merged_details.get("adults", 2)

        children = merged_details.get("children", 0)



        missing_info = []

        if not city:

            missing_info.append("destination city")

        if not check_in:

            missing_info.append("check-in date")

        if not check_out:

            missing_info.append("check-out date")





        if missing_info:

            needs = ", ".join(missing_info)

            response_text = (f"🏨 To book a hotel in {city or 'your destination'}, I need the {needs}. "

                             f"Please provide the missing information.")





            user_context_store[hotel_context_key] = merged_details

            print(f"  🏨 Stored partial data in context for {user_id}: {merged_details}")

            return response_text





        if hotel_context_key in user_context_store:

            del user_context_store[hotel_context_key]

            print(f"  🏨 Cleared booking context for {user_id}.")




        payload = {

            "city": city,

            "checkIn": check_in,

            "checkOut": check_out,

            "adults": int(adults),

            "children": int(children),

        }




        retry_count = 0

        while retry_count <= self.max_retries:

            cdp_result = self._call_cdp_service(payload)



            if not cdp_result:

                return "🏨 Sorry, I couldn't reach the hotel booking service right now. Please try again later."



            if "checkout_link" in cdp_result:

                checkout_link = cdp_result["checkout_link"]

                provider = cdp_result.get("provider", "a hotel site")



                if provider.lower() == "booking" and not checkout_link.startswith(SECURE_BOOKING_PREFIX):

                    retry_count += 1

                    print(f"  🏨 Checkout link is not secure (attempt {retry_count}/{self.max_retries}). Retrying...")

                    time.sleep(2)

                    continue



                return (f"🏨 I found a checkout option for you!\n\n"

                        f"🔗 Provider: {provider}\n"

                        f"🌐 Link: {checkout_link}\n\n"

                        f"Please review and complete your booking on their website.")



            else:

                error_msg = cdp_result.get("error", "Unknown error from booking service.")

                reason = cdp_result.get("reason", "")

                full_reason = f" ({reason})" if reason else ""

                print(f"  🏨 CDP Checkout failed: {error_msg}{full_reason}")

                return (f"🏨 Sorry, I couldn't complete the checkout automatically: {error_msg}{full_reason}. "

                        f"You can try searching for hotels manually using your preferred site.")



        print(f"  🏨 Failed to get a secure checkout link after {self.max_retries} retries.")


        if "checkout_link" in cdp_result:

             checkout_link = cdp_result["checkout_link"]

             provider = cdp_result.get("provider", "a hotel site")

             return (f"🏨 I found a checkout option for you (note: this might not be the final secure page):\n\n"

                     f"🔗 Provider: {provider}\n"

                     f"🌐 Link: {checkout_link}\n\n"

                     f"Please review and complete your booking on their website. "

                     f"If this doesn't look right, you might need to search manually.")



        return "🏨 An unexpected error occurred while trying to book your hotel. Please try again."



    def _call_cdp_service(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:

        """
        Calls the Node.js CDP /hotels/checkout endpoint with the given payload.
        Returns the JSON response or None on failure.
        """

        try:

            print(f"  🏨 Sending booking request to Node.js CDP: {payload}")

            response = self.session.post(

                CDP_HOTELS_ENDPOINT,

                json=payload,

                timeout=CDP_REQUEST_TIMEOUT

            )


            response.raise_for_status()

            cdp_result = response.json()

            print(f"  🏨 Received CDP response: {cdp_result}")

            return cdp_result

        except requests.exceptions.Timeout:

            print(f"  🏨 Timeout calling Node.js CDP server.")

        except requests.exceptions.RequestException as e:


            print(f"  🏨 Error calling Node.js CDP server: {e}")

        except json.JSONDecodeError as e:


            print(f"  🏨 Error decoding JSON response from Node.js CDP server: {e}")

        except Exception as e:


            print(f"  🏨 Unexpected error calling Node.js CDP server: {e}")

        return None



    

    def __del__(self):

        """Cleanup: stop the CDP server when this object is destroyed."""

        if MANAGE_CDP_SUBPROCESS:

            self._stop_cdp_server()




hotel_booking_manager = HotelBookingManager()




def handle_booking_request(message: str, user_id: str, user_context_store: Dict[str, Any]) -> str:

    return hotel_booking_manager.handle_booking_request(message, user_id, user_context_store)

