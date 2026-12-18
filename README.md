# JARVIS v0.1

A modular Python CLI personal AI assistant inspired by Iron Man's JARVIS, powered by the Google Gemini API (`google-genai`).

## Project Structure

```text
Assistant/
├── assistant/
│   ├── __init__.py     # Package exports
│   ├── config.py       # .env loading & validated Settings dataclass
│   ├── engine.py       # JarvisEngine wrapping the google-genai chat session
│   └── commands.py     # Extensible slash-command registry (/clear, /exit)
├── main.py             # Runnable CLI chat loop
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

Copy `.env.example` to `.env` and replace the placeholder with your Gemini API key (available from [Google AI Studio](https://aistudio.google.com/apikey)):

**Windows (PowerShell)**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_actual_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TEMPERATURE=0.7
```

### 4. Run JARVIS

```bash
python main.py
```

## Built-in Commands

| Command | Action |
| --- | --- |
| `/clear` | Resets conversation history for the current session |
| `/exit` | Exits the CLI with a witty sign-off |

`Ctrl+C` and `Ctrl+D` / `Ctrl+Z` also exit cleanly.

## Configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Yes | — | Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `GEMINI_TEMPERATURE` | No | `0.7` | Sampling temperature (`0.0` to `2.0`) |

## Extending JARVIS (Future Iterations)

The core engine and command layer are separated from CLI I/O so new features slot in cleanly:

- **Voice I/O:** Wrap `JarvisEngine.send()` with speech-to-text and text-to-speech adapters instead of `input()` / `print()`.
- **Web search & system tools:** Pass tool callables via `JarvisEngine(settings, tools=[...])` to enable Gemini function calling.
- **New commands:** Register additional handlers in `assistant/commands.py` with `registry.register("/name", handler, description="...")`.
