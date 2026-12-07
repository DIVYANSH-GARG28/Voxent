# Voxent

Your personal AI voice assistant for voice commands, real-time Gemini conversations, and Google Calendar scheduling.

## Pages & Backend

### 1. Landing & Login (`index.html`)
- **Navbar**: Sticky header with brand indicator, custom **Lightbulb Theme Switch** (Light/Dark mode), and **Try Voxent** button.
- **Hero Section**: Full-bleed **SoftAurora** WebGL2 background with mouse interaction, click pulses, and animated voice waveform preview.
- **Feature Cards**: 3-column Spotlight Bento grid (*Natural Voice Calls*, *Instant Task Execution*, *Disposable BYOK*).
- **Try Voxent Banner**: Full-bleed bottom CTA banner powered by the **Heatwave** WebGL2 shader.
- **TargetCursor**: Spring-physics reticle cursor that snaps onto interactive `.cursor-target` elements.
- **LightRays Login Modal**: Volumetric **LightRays** shining from a glowing top lamp-line strip, with Name, Email, and disposable Gemini API Key inputs (stored only in `sessionStorage`, never in a database), plus **FuseButton** with an undoable initialization countdown before launching `app.html`.

### 2. Voice Assistant Workspace (`app.html`)
- **ShapeGrid Background**: Full-page diagonal drifting grid with cursor-tracking cell illumination and click cascade rings.
- **CrystalizedBall**: Interactive WebGL2 plasma orb (`ogl`) that reacts to cursor movement and live voice amplitude.
- **VoicePill**: Expandable mic capsule with live elapsed timer, scrolling audio waveform, slide-left-to-cancel gesture, and Web Audio API mic input.
- **Voice-Only Prompt & Gemini Response**: Transcribes spoken input via Web Speech API (`SpeechRecognition`), sends it to `/api/chat`, and speaks the reply aloud via `SpeechSynthesis`.

### 3. Python Backend (`api_server.py`, `calendar_tool.py`, `auth_server.py`)
- **Lightweight Flask Server (`api_server.py`)**: Serves `index.html`, `app.html`, and `POST /api/chat` on `http://127.0.0.1:5000`.
- **Low Token Consumption**: Trims history to the last 8 messages (`MAX_HISTORY = 8`), caps output at 160 tokens (`MAX_OUTPUT_TOKENS = 160`), and reuses HTTP connections via `requests.Session()`.
- **Gemini Function Calling**: Automatically invokes `check_availability`, `find_next_available_slots`, and `book_meeting` from `calendar_tool.py` during voice conversations.

## Screenshots

| Landing Page | Voice Workspace |
| :---: | :---: |
| ![Landing Page](screenshots/landing.png) | ![Voice Workspace](screenshots/app.png) |

## Setup & Usage

```powershell
cd Voxent
pip install -r requirements.txt
python api_server.py
```

1. Open `http://127.0.0.1:5000` in Chrome or Edge.
2. Click **Try Voxent**, enter your Name, Email, and a disposable Gemini API key.
3. Wait for **FuseButton** initialization to complete, then tap or hold **VoicePill** on `app.html` to speak.
