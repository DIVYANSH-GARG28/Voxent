import os
import requests
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from calendar_tool import book_meeting, check_availability, find_next_available_slots

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_HISTORY = 8
MAX_OUTPUT_TOKENS = 160
http = requests.Session()

CALENDAR_TOOLS = [{
    "functionDeclarations": [
        {
            "name": "check_availability",
            "description": "Check calendar availability for a date (YYYY-MM-DD).",
            "parameters": {
                "type": "OBJECT",
                "properties": {"date_iso": {"type": "STRING", "description": "Date in YYYY-MM-DD"}},
                "required": ["date_iso"]
            }
        },
        {
            "name": "find_next_available_slots",
            "description": "Find next open calendar slots starting from a date (YYYY-MM-DD).",
            "parameters": {
                "type": "OBJECT",
                "properties": {"date_iso": {"type": "STRING", "description": "Start date in YYYY-MM-DD"}},
                "required": ["date_iso"]
            }
        },
        {
            "name": "book_meeting",
            "description": "Book a calendar meeting at an ISO datetime.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "date_time_iso": {"type": "STRING", "description": "ISO datetime e.g. 2026-12-08T15:00:00"},
                    "name": {"type": "STRING", "description": "Meeting title or attendee name"},
                    "email": {"type": "STRING", "description": "Guest email (optional)"}
                },
                "required": ["date_time_iso", "name"]
            }
        }
    ]
}]

TOOL_MAP = {
    "check_availability": lambda args: check_availability(date_iso=args.get("date_iso")),
    "find_next_available_slots": lambda args: find_next_available_slots(date_iso=args.get("date_iso")),
    "book_meeting": lambda args: book_meeting(
        date_time_iso=args.get("date_time_iso"),
        name=args.get("name", "User"),
        email=args.get("email", "")
    )
}


@app.route('/')
def serve_index():
    return send_file(os.path.join(BASE_DIR, 'index.html'))


@app.route('/app.html')
def serve_app():
    return send_file(os.path.join(BASE_DIR, 'app.html'))


@app.route('/api/chat', methods=['POST'])
def handle_chat():
    data = request.get_json(silent=True) or {}
    messages = list(data.get('messages', [])[-MAX_HISTORY:])
    api_key = (data.get('api_key') or '').strip()
    user_name = (data.get('user_name') or 'User').strip()

    if not api_key:
        return jsonify({"error": "No Gemini API key provided."}), 400
    if not messages:
        return jsonify({"error": "No messages provided."}), 400

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    base_payload = {
        "systemInstruction": {
            "parts": [{"text": f"You are Voxent, a concise voice assistant for {user_name}. Reply in 1-3 short spoken sentences."}]
        },
        "tools": CALENDAR_TOOLS,
        "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS, "temperature": 0.6}
    }

    try:
        for _ in range(2):
            res = http.post(url, json={**base_payload, "contents": messages}, timeout=20)
            res_data = res.json()
            parts = res_data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            if not parts:
                return jsonify({"error": res_data.get("error", {}).get("message", "No response from Gemini.")}), 502

            call = next((p.get("functionCall") for p in parts if "functionCall" in p), None)
            if call:
                fn = TOOL_MAP.get(call.get("name"))
                tool_result = fn(call.get("args", {})) if fn else "Unknown tool."
                messages.append({"role": "model", "parts": [{"functionCall": call}]})
                messages.append({"role": "function", "parts": [{"functionResponse": {"name": call["name"], "response": {"result": str(tool_result)}}}]})
                continue

            text = next((p.get("text") for p in parts if "text" in p), None)
            if text:
                return jsonify({"response": text.strip()})

        return jsonify({"error": "No text response from Gemini."}), 502
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == '__main__':
    print("Voxent API Server running on http://127.0.0.1:5000")
    app.run(port=5000, threaded=True)
