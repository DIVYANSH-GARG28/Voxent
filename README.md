# Voxent

Your personal AI voice assistant for voice commands and tasks via simple voice calls.

## Pages

### 1. Landing & Login (`index.html`)
- **Navbar**: Sticky header with brand indicator, Light/Dark mode toggle, and Login button.
- **Hero Section**: Full-bleed **SoftAurora** WebGL2 background with mouse interaction, click pulses, and animated voice waveform preview.
- **Feature Cards**: 3-column Spotlight Bento grid (*Natural Voice Calls*, *Instant Task Execution*, *Disposable BYOK*).
- **Try Voxent Banner**: Full-bleed bottom CTA banner powered by the **Heatwave** WebGL2 shader.
- **TargetCursor**: Spring-physics reticle cursor that snaps onto interactive `.cursor-target` elements.
- **Velora Lamp Login Modal**: Glowing lamp-line header with Name, Email, and disposable Gemini API Key inputs (stored only in `sessionStorage`, never in a database), plus **FuseButton** with an undoable initialization countdown before launching `app.html`.

### 2. Voice Assistant Workspace (`app.html`)
- **ShapeGrid Background**: Full-page diagonal drifting grid with cursor-tracking cell illumination and click cascade rings.
- **CrystalizedBall**: Interactive WebGL2 plasma orb (`ogl`) that reacts to cursor movement and live voice amplitude.
- **VoicePill**: Expandable mic capsule with live elapsed timer, scrolling audio waveform, slide-left-to-cancel gesture, and Web Audio API mic input (with simulated fallback).
- **Voice-Only Prompt & Gemini Response**: Transcribes spoken input via Web Speech API (`SpeechRecognition`) and sends it to `gemini-2.0-flash` using the session's disposable API key.

## Screenshots

<!-- Add your screenshots in a `screenshots/` folder and link them below -->
| Landing Page | Voice Workspace |
| :---: | :---: |
| ![Landing Page](screenshots/landing.png) | ![Voice Workspace](screenshots/app.png) |

## Usage

1. Open `index.html` in a modern browser.
2. Click **Login** (or **Get Started**), enter your Name, Email, and a disposable Gemini API key.
3. Wait for the **FuseButton** initialization to complete, or click **Undo** to cancel.
4. On `app.html`, tap or hold **VoicePill** to speak and view Gemini's response.
