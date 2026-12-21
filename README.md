# JARVIS v0.2

A modular Python personal AI assistant inspired by Iron Man's JARVIS, powered by the Google Gemini API (`google-genai`). Features allowlisted system tool calling, British voice output (`edge-tts` with offline `pyttsx3` fallback), a minimalist Matte-Black & Electric Lime Web HUD, and the classic CLI mode as a fallback.

## Project Structure

```text
Assistant/
├── assistant/
│   ├── __init__.py     # Package exports
│   ├── config.py       # .env loading & validated Settings dataclass
│   ├── engine.py       # JarvisEngine wrapping Gemini chat + function calling
│   ├── tools.py        # Safe allowlisted tools (stats, open app, open website)
│   ├── voice.py        # TTS (edge-tts -> pyttsx3 fallback) + mute toggle + optional CLI STT
│   └── commands.py     # Extensible CLI slash-command registry
├── web/
│   ├── index.html      # Minimalist Web HUD markup
│   ├── style.css       # Matte-black (#050505) & Electric Lime (#C6FF00) theme + orb animations
│   └── app.js          # Web Speech API STT, live chat, TTS playback, telemetry strip
├── main.py             # CLI mode (fallback)
├── server.py           # FastAPI backend serving the Web HUD and REST API
├── prompts.py          # JARVIS system prompt, greeting, and sign-offs
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── .gitignore
└── README.md
```

## Setup

### 1. Create and activate a virtual environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure your API key

Copy `.env.example` to `.env` and add your Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey):

**Windows (PowerShell)**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

```env
GEMINI_API_KEY=your_actual_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TEMPERATURE=0.7
JARVIS_VOICE=en-GB-RyanNeural
JARVIS_HOST=127.0.0.1
JARVIS_PORT=8000
```

## Running JARVIS

### Web HUD (recommended)

```bash
python server.py
```

Then open `http://127.0.0.1:8000` in Chrome or Edge for full push-to-talk Web Speech API microphone support.

- **Status orb:** animates across `STANDBY`, `LISTENING`, `PROCESSING`, and `SPEAKING`
- **Telemetry strip:** live CPU, RAM, battery (when available), and clock
- **Controls:** push-to-talk mic button, text input (`Enter` to send), mute/unmute toggle, and clear-memory button
- **Tool badges:** displays which local tool executed for a reply

### CLI Mode (fallback)

```bash
python main.py
```

To start CLI mode with spoken output enabled:

```bash
python main.py --voice
```

## Built-in System Tools (Function Calling)

All local actions are strictly allowlisted—no arbitrary shell command execution:

| Tool | Description |
| --- | --- |
| `get_system_stats()` | Returns CPU usage, RAM usage, battery status (if available), and local date/time via `psutil` |
| `open_application(app_name)` | Launches allowlisted Windows apps: Chrome, VS Code, Notepad, Calculator, File Explorer, Spotify, Terminal, Paint, Task Manager, Settings |
| `open_website(url)` | Opens validated `http://` / `https://` URLs in the default browser |

## CLI Commands

| Command | Action |
| --- | --- |
| `/clear` | Resets conversation history for the current session |
| `/stats` | Prints CPU, RAM, battery, and current time |
| `/mute` | Mutes speech output |
| `/unmute` | Unmutes speech output |
| `/voice [on\|off]` | Toggles or explicitly sets speech output |
| `/listen` | Optional CLI microphone capture (requires `SpeechRecognition` + `PyAudio`) |
| `/exit` | Exits with a witty sign-off |

`Ctrl+C` and `Ctrl+D` / `Ctrl+Z` also exit cleanly.

## Configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Yes | — | Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `GEMINI_TEMPERATURE` | No | `0.7` | Sampling temperature (`0.0` to `2.0`) |
| `JARVIS_VOICE` | No | `en-GB-RyanNeural` | `edge-tts` voice ID (`pyttsx3` used offline) |
| `JARVIS_HOST` | No | `127.0.0.1` | FastAPI bind host |
| `JARVIS_PORT` | No | `8000` | FastAPI bind port |
