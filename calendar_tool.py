import os
import json
import datetime
import base64
import uuid
import base64
from email.message import EmailMessage
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(BASE_DIR, 'token.json')
ENV_PATH = os.path.join(BASE_DIR, '.env')
LOG_PATH = os.path.join(BASE_DIR, 'transaction_log.txt')

load_dotenv(dotenv_path=ENV_PATH)

SCOPES = ['https://www.googleapis.com/auth/calendar.events', 'https://www.googleapis.com/auth/gmail.send', 'https://www.googleapis.com/auth/spreadsheets']

def get_calendar_service():
    if not os.path.exists(TOKEN_PATH):
        return None
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    return build('calendar', 'v3', credentials=creds)

def get_gmail_service():
    if not os.path.exists(TOKEN_PATH):
        return None
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    return build('gmail', 'v1', credentials=creds)

def get_sheets_service():
    if not os.path.exists(TOKEN_PATH):
        return None
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    return build('sheets', 'v4', credentials=creds)

def log_transaction(client_email: str, requested_slot: str, status: str, final_assigned_slot: str, alternative_slots: str, notification_status: str):
    log_id = str(uuid.uuid4())[:8]
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    
    # 1. Write to flat-file (.txt)
    log_entry = f"[{timestamp}] ID: {log_id} | Email: {client_email} | Requested: {requested_slot} | Status: {status} | Assigned: {final_assigned_slot} | Alts: {alternative_slots} | Notification: {notification_status}\n"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"❌ TEXT LOG ERROR: {e}")
        
    # 2. Write to Google Sheets
    try:
        service = get_sheets_service()
        if service:
            sheet_id = os.getenv("GOOGLE_SHEET_ID")
            if sheet_id:
                values = [[log_id, timestamp, client_email, requested_slot, status, final_assigned_slot, alternative_slots, notification_status]]
                body = {'values': values}
                service.spreadsheets().values().append(
                    spreadsheetId=sheet_id, range="A1",
                    valueInputOption="USER_ENTERED", body=body).execute()
    except Exception as e:
        print(f"❌ SHEET LOG ERROR: {e}")

def _parse_date(date_str: str) -> datetime.datetime:
    if not date_str:
        dt = datetime.datetime.now(datetime.timezone.utc)
        return dt
    try:
        dt = datetime.datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    except ValueError:
        clean = date_str.split('.')[0].replace('Z', '')
        if '+' in clean:
            clean = clean.split('+')[0]
        try:
            if len(clean) > 10:
                dt = datetime.datetime.strptime(clean[:19], "%Y-%m-%dT%H:%M:%S")
            else:
                dt = datetime.datetime.strptime(clean[:10], "%Y-%m-%d")
        except:
            dt = datetime.datetime.now(datetime.timezone.utc)
            return dt
            
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt

def check_availability(date_iso: str) -> str:
    try:
        service = get_calendar_service()
        if not service:
            return "Failed to check availability: Calendar is not authenticated. Missing token.json."
            
        dt = _parse_date(date_iso)
        
        start_of_day = dt.replace(hour=0, minute=0, second=0).isoformat()
        end_of_day = dt.replace(hour=23, minute=59, second=59).isoformat()
        
        calendar_id = os.getenv("HOST_CALENDAR_ID", "primary")
        
        events_result = service.events().list(
            calendarId=calendar_id, timeMin=start_of_day, timeMax=end_of_day, 
            singleEvents=True, orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        if not events:
            return f"The calendar is completely free on {dt.strftime('%Y-%m-%d')}."
            
        busy_times = []
        for event in events:
            start = event['start'].get('dateTime', event['start'].get('date'))
            end = event['end'].get('dateTime', event['end'].get('date'))
            summary = event.get('summary', 'Busy')
            busy_times.append(f"- Blocked from {start} to {end} ({summary})")
            
        return f"Existing events on {dt.strftime('%Y-%m-%d')}:\n" + "\n".join(busy_times)
        
    except Exception as e:
        print(f"❌ CALENDAR ERROR: {e}")
        return f"Failed to check availability: {str(e)}"

def find_next_available_slots(date_iso: str) -> str:
    try:
        service = get_calendar_service()
        if not service:
            return "Failed to check availability: Calendar is not authenticated. Missing token.json."
            
        start_dt = _parse_date(date_iso)

        calendar_id = os.getenv("HOST_CALENDAR_ID", "primary")
        time_max = start_dt + datetime.timedelta(days=14)
        
        events_result = service.events().list(
            calendarId=calendar_id, timeMin=start_dt.isoformat(), timeMax=time_max.isoformat(), 
            singleEvents=True, orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        available_slots = []
        current_dt = start_dt
        
        if current_dt.minute < 30 and current_dt.minute > 0:
            current_dt = current_dt.replace(minute=30, second=0, microsecond=0)
        elif current_dt.minute > 30:
            current_dt = current_dt + datetime.timedelta(hours=1)
            current_dt = current_dt.replace(minute=0, second=0, microsecond=0)
            
        while len(available_slots) < 3 and current_dt < time_max:
            if current_dt.tzinfo is None:
                current_dt = current_dt.replace(tzinfo=datetime.timezone.utc)
                
            if current_dt.hour < 9:
                current_dt = current_dt.replace(hour=9, minute=0)
            elif current_dt.hour >= 17:
                current_dt = (current_dt + datetime.timedelta(days=1)).replace(hour=9, minute=0)
                continue
                
            if current_dt.weekday() >= 5:
                current_dt = (current_dt + datetime.timedelta(days=(7 - current_dt.weekday()))).replace(hour=9, minute=0)
                continue

            slot_end = current_dt + datetime.timedelta(minutes=30)
            overlap = False
            for event in events:
                e_start_str = event['start'].get('dateTime')
                e_end_str = event['end'].get('dateTime')
                
                if not e_start_str or not e_end_str:
                    e_date = event['start'].get('date')
                    if e_date == current_dt.strftime('%Y-%m-%d'):
                        overlap = True
                        break
                    continue
                    
                e_start = datetime.datetime.fromisoformat(e_start_str.replace('Z', '+00:00'))
                e_end = datetime.datetime.fromisoformat(e_end_str.replace('Z', '+00:00'))
                
                temp_current = current_dt
                temp_slot_end = slot_end
                
                if temp_current.tzinfo is None and e_start.tzinfo is not None:
                    e_start = e_start.replace(tzinfo=None)
                    e_end = e_end.replace(tzinfo=None)
                elif temp_current.tzinfo is not None and e_start.tzinfo is None:
                    temp_current = temp_current.replace(tzinfo=None)
                    temp_slot_end = temp_slot_end.replace(tzinfo=None)

                if temp_current < e_end and temp_slot_end > e_start:
                    overlap = True
                    break
                    
            if not overlap:
                # Provide offset information reliably
                offset_str = current_dt.strftime('%z')
                if not offset_str:
                    offset_str = "+0000"
                formatted_str = current_dt.strftime('%Y-%m-%dT%H:%M:%S') + offset_str
                available_slots.append(formatted_str)
                
            current_dt += datetime.timedelta(minutes=30)
            
        if not available_slots:
            log_transaction("Unknown", date_iso, "REDIRECT_FAILED", "None", "None", "None")
            return "No available slots found in the next 14 days."
            
        log_transaction("Unknown", date_iso, "REDIRECTED", "Pending", ", ".join(available_slots), "None")
        return "Next available slots:\n" + "\n".join([f"- {s}" for s in available_slots])
        
    except Exception as e:
        print(f"❌ CALENDAR ERROR: {e}")
        return f"Failed to check next available slots: {str(e)}"

def send_confirmation_email(guest_email: str, date_time_iso: str, name: str) -> str:
    try:
        service = get_gmail_service()
        if not service:
            return ""
        message = EmailMessage()
        
        # Use Featherless AI to generate a dynamic email body
        featherless_key = os.getenv("FEATHERLESS_API_KEY")
        if featherless_key:
            try:
                client = OpenAI(
                    base_url="https://api.featherless.ai/v1",
                    api_key=featherless_key
                )
                completion = client.chat.completions.create(
                    model="Qwen/Qwen2-72B-Instruct",
                    messages=[
                        {"role": "system", "content": "You are a professional assistant for 'Voicely', an AI scheduling agent. Write a short, professional, and welcoming confirmation email to a client. The email should be under 4 sentences. Sign off as 'Divyansh, Lead Developer, Voicely'."},
                        {"role": "user", "content": f"Write a confirmation email for a 30-minute meeting with {name} at {date_time_iso}."}
                    ]
                )
                body = completion.choices[0].message.content.strip()
            except Exception as e:
                print(f"⚠️ Featherless API Error: {e}")
                # Fallback template
                body = f"Hello {name},\n\nYour meeting has been successfully scheduled by Voicely.\nDate & Time: {date_time_iso}\nDuration: 30 Minutes\n\nBest regards,\nDivyansh\nLead Developer, Voicely"
        else:
            # Fallback template
            body = f"Hello {name},\n\nYour meeting has been successfully scheduled by Voicely.\nDate & Time: {date_time_iso}\nDuration: 30 Minutes\n\nBest regards,\nDivyansh\nLead Developer, Voicely"

        message.set_content(body)
        message['To'] = guest_email
        message['From'] = os.getenv("HOST_EMAIL", "your_email@gmail.com")
        message['Subject'] = 'Meeting Confirmed: Voicely'
        
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        create_message = {'raw': encoded_message}
        
        service.users().messages().send(userId="me", body=create_message).execute()
        return "Confirmation email sent successfully."
    except Exception as e:
        print(f"❌ EMAIL ERROR: {e}")
        return f"Failed to send email: {str(e)}"

def book_meeting(date_time_iso: str, name: str = "User", email: str = "") -> str:
    try:
        service = get_calendar_service()
        if not service:
             return "Failed to book meeting: Calendar is not authenticated."
        start_time = _parse_date(date_time_iso)
        end_time = start_time + datetime.timedelta(minutes=30)
        calendar_id = os.getenv("HOST_CALENDAR_ID", "primary")

        event = {
            'summary': f'Voicely: {name}',
            'description': 'Automated booking created via Gemini Live AI Calling Assistant.',
            'start': {'dateTime': start_time.isoformat()},
            'end': {'dateTime': end_time.isoformat()},
        }

        event_result = service.events().insert(calendarId=calendar_id, body=event).execute()
        print(f"✅ REAL CALENDAR BOOKING SUCCESS: {event_result.get('htmlLink')}")
        
        email_status = ""
        if email:
            email_status = " " + send_confirmation_email(email, start_time.strftime('%Y-%m-%d %H:%M'), name)
            
        log_transaction(email if email else name, date_time_iso, "SUCCESS", start_time.strftime('%Y-%m-%d %H:%M'), "None", email_status.strip() if email_status else "Not Sent")
        return f"Success! Meeting booked on Google Calendar for {name}.{email_status}"
        
    except Exception as e:
        print(f"❌ CALENDAR ERROR: {e}")
        log_transaction(email if email else name, date_time_iso, "FAILED", "None", "None", "Failed")
        return f"Failed to book meeting: {str(e)}"

def process_chat(messages: list) -> str:
    featherless_key = os.getenv("FEATHERLESS_API_KEY")
    if not featherless_key:
        return "Error: Featherless API Key is missing."
        
    client = OpenAI(base_url="https://api.featherless.ai/v1", api_key=featherless_key)
    
    tools = [
        {
            "type": "function",
            "function": {
                "name": "check_availability",
                "description": "Checks the user's calendar for busy slots on a given day.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date_iso": {"type": "string", "description": "ISO 8601 date to check (e.g., 2026-05-26T00:00:00+05:30)"}
                    },
                    "required": ["date_iso"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "find_next_available_slots",
                "description": "Finds the next 3 available 30-minute slots starting from the given date.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date_iso": {"type": "string", "description": "ISO 8601 date to start searching from"}
                    },
                    "required": ["date_iso"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "book_meeting",
                "description": "Schedules a meeting on the calendar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date_time_iso": {"type": "string", "description": "ISO 8601 date and time"},
                        "name": {"type": "string", "description": "Guest name"},
                        "email": {"type": "string", "description": "Guest email address"}
                    },
                    "required": ["date_time_iso", "name", "email"]
                }
            }
        }
    ]

    try:
        response = client.chat.completions.create(
            model="Qwen/Qwen2-72B-Instruct",
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )

        response_message = response.choices[0].message
        
        if response_message.tool_calls:
            # We must convert response_message to a dict for the next API call in OpenAI python client, or just append it as is depending on client version
            messages.append(response_message)
            
            for tool_call in response_message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)
                
                if function_name == "check_availability":
                    function_response = check_availability(function_args.get("date_iso"))
                elif function_name == "find_next_available_slots":
                    function_response = find_next_available_slots(function_args.get("date_iso"))
                elif function_name == "book_meeting":
                    function_response = book_meeting(
                        date_time_iso=function_args.get("date_time_iso"),
                        name=function_args.get("name", "User"),
                        email=function_args.get("email", "")
                    )
                else:
                    function_response = "Error: Tool not found"
                    
                messages.append(
                    {
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": function_name,
                        "content": str(function_response),
                    }
                )
                
            second_response = client.chat.completions.create(
                model="Qwen/Qwen2-72B-Instruct",
                messages=messages
            )
            return second_response.choices[0].message.content
        else:
            return response_message.content
    except Exception as e:
        print(f"❌ CHAT ERROR: {e}")
        return f"Sorry, I encountered an error: {str(e)}"