import requests
import time
from datetime import datetime
import json

# --- CONFIGURATION ---
# Your list of courses to watch.
COURSES_TO_WATCH = [
    {
        'subject': 'ENGR',
        'number': '102',
        'term': '202601',
        'crn': '14754'
    }
]

CHECK_INTERVAL_SECONDS = 1200
DISCORD_WEBHOOK_URL = 'Put your Discord webhook URL here for notifications'
# --- END CONFIGURATION ---

SEARCH_URL = 'https://classes.oregonstate.edu/api/?page=fose&route=search'
DETAILS_URL = 'https://classes.oregonstate.edu/api/?page=fose&route=details'
HEADERS = {
    'Content-Type': 'application/json',
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
}

def send_discord_notification(message):
    """Sends a message to a Discord webhook."""
    if not DISCORD_WEBHOOK_URL or 'YOUR_WEBHOOK_URL_HERE' in DISCORD_WEBHOOK_URL:
        return
    payload = {"content": message}
    try:
        requests.post(DISCORD_WEBHOOK_URL, json=payload, headers=HEADERS)
    except requests.exceptions.RequestException as e:
        print(f"Failed to send Discord notification: {e}")

def check_class(course_info):
    """Checks the API using the most appropriate route and parses the response correctly."""
    course_subject = course_info['subject']
    course_number = course_info['number']
    course_crn = course_info.get('crn')

    course_key_str = f"{course_subject} {course_number}"
    if course_crn:
        course_key_str += f" (CRN: {course_crn})"

    # Use the 'details' route if we have a CRN for a more direct response.
    # Otherwise, use the 'search' route for the whole course.
    if course_crn:
        api_url = DETAILS_URL
        payload = {
            'srcdb': course_info['term'],
            'key': f'crn:{course_crn}',
            'group': f'code:{course_subject} {course_number}'
        }
    else:
        api_url = SEARCH_URL
        payload = {
            "other": {"srcdb": course_info['term']},
            "criteria": [{"field": "subject", "value": course_subject},
                         {"field": "courseNumber", "value": course_number}]
        }

    try:
        print(f"[{datetime.now():%I:%M:%S %p}] Checking {course_key_str}...")
        response = requests.post(api_url, json=payload, headers=HEADERS)
        response.raise_for_status()
        data = response.json()

        if 'fatal' in data:
            print(f"  -> API Error for {course_key_str}: {data['fatal']}.")
            return False

        found_opening = False

        # --- PARSING FIX ---
        # The logic is now split to handle the two different response types.
        if api_url == DETAILS_URL:
            # The 'details' route returns a single object for the CRN.
            # We can check for seats directly.
            # Note: The API returns these values as strings, so we cast to int.
            seats_available = int(data.get('ssbsect_seats_avail', 0))
            if seats_available > 0:
                print("\n" + "=" * 30)
                print(f"🎉 SUCCESS! Opening Found for CRN: {data['crn']} 🎉")
                print(f"  Course: {data['code']} - {data['title']}")
                print(f"  Seats Available: {seats_available}")
                print("=" * 30 + "\n")
                send_discord_notification(
                    f"🎉 **Opening Found!** 🎉\n**Course:** {course_key_str}\n**Seats Available:** `{seats_available}`\n**CRN:** `{data['crn']}`")
                found_opening = True

        elif api_url == SEARCH_URL:
            # The 'search' route returns a list of results with sections inside.
            if data.get('results'):
                for result in data['results']:
                    for section in result.get('sections', []):
                        if section.get('enrollment', {}).get('seats_available', 0) > 0:
                            print("\n" + "=" * 30)
                            print(f"🎉 SUCCESS! Opening Found for CRN: {section['crn']} 🎉")
                            print(f"  Course: {result['code']} - {result['title']}")
                            print(f"  Seats Available: {section['enrollment']['seats_available']}")
                            print("=" * 30 + "\n")
                            send_discord_notification(
                                f"🎉 **Opening Found!** 🎉\n**Course:** {course_key_str}\n**Seats Available:** `{section['enrollment']['seats_available']}`\n**CRN:** `{section['crn']}`")
                            found_opening = True
                            break  # Stop checking sections
                    if found_opening:
                        break  # Stop checking results
        # --- END OF FIX ---

        if not found_opening:
            print(f"  -> No openings found in {course_key_str}.")

        return found_opening

    except Exception as e:
        print(f"  -> An error occurred while checking {course_key_str}: {e}")
        return False


# Main execution loop
if __name__ == "__main__":
    active_courses = list(COURSES_TO_WATCH)
    while active_courses:
        # get current time and print it
        current_time = datetime.now().strftime("%I:%M:%S %p")
        print(f"\n--- Starting new check cycle for {len(active_courses)} course(s) at {current_time} ---")
        for course in active_courses[:]:
            if check_class(course):
                active_courses.remove(course)
        if active_courses:
            print(f"\n--- Cycle complete. Waiting for {CHECK_INTERVAL_SECONDS // 60} minutes. ---")
            time.sleep(CHECK_INTERVAL_SECONDS)
    print("\nScript finished: all classes have been found or removed.")