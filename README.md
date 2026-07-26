<h1 align="center">
  <br>
  🎵 Aion Track Organizer
  <br>
</h1>

<p align="center">
  <strong>AI-powered music metadata tagger, artwork fetcher, and file organizer</strong>
  <br>
  Identifies your tracks across 10+ music databases and writes clean, complete tags — all from a sleek local UI.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black">
  <img alt="Vite" src="https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green">
</p>

---

## ✨ Features

| Feature | Details |
|---|---|
| **Multi-source identification** | AcoustID fingerprinting, MusicBrainz, iTunes, Spotify, Last.fm, Discogs, VGMdb, TheAudioDB, Cover Art Archive |
| **AI Referee** | Gemini resolves conflicts between sources and picks the best metadata |
| **Synced Lyrics** | LRCLIB (LRC) + Genius fallback |
| **Artwork fetching** | Downloads and embeds up to 1000×1000 cover art |
| **File organization** | Renames and moves files based on a configurable pattern |
| **Format support** | MP3, FLAC, M4A, AAC, OGG, OPUS, WAV |
| **Transcoder** | Convert between formats with configurable bitrate |
| **Inline diff viewer** | Review proposed tag changes before applying — field by field |
| **Pipeline presets** | Free Tier, Personal API, Full Stack — one click to configure |
| **Zero lock-in** | All settings stored locally, all keys in your own `.env` |

---

## 🏗 Architecture

```
Track Organizer/
├── backend/              # Python FastAPI server
│   ├── main.py           # API routes (/api/identify, /api/write-tags, ...)
│   ├── apis.py           # All external API integrations
│   ├── .env              # Your local secrets (NOT committed)
│   └── .env.example      # Template — copy and fill in your keys
├── frontend/             # React + Vite UI
│   └── src/
│       ├── App.jsx       # Main application component
│       └── index.css     # Global styles (dark theme, glassmorphism)
└── start.ps1             # One-click launcher (Windows)
```

The backend runs as a local FastAPI server (default: `http://localhost:8000`). The frontend talks to it via `http://localhost:5173` (dev) or can be built and served statically.

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** and **npm**
- **FFmpeg** (required for transcoding and fingerprinting)
  - Windows: `winget install ffmpeg` or download from https://ffmpeg.org/download.html
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`

### 1. Clone the repo

```bash
git clone https://github.com/AmiraliNotFound/Aion-Track-Organizer.git
cd Aion-Track-Organizer
```

### 2. Set up the backend

```bash
# Create a virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt
```

### 3. Configure your API keys

```bash
# Copy the example config
cp backend/.env.example backend/.env
```

Open `backend/.env` and fill in your keys (see [API Keys Setup](#-api-keys-setup) below).

### 4. Set up the frontend

```bash
cd frontend
npm install
cd ..
```

### 5. Launch everything

**Windows (PowerShell):**
```powershell
.\start.ps1
```

**Manual (any OS):**

In terminal 1 (backend):
```bash
cd backend
uvicorn main:app --reload --port 8000
```

In terminal 2 (frontend):
```bash
cd frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## 🔑 API Keys Setup

All keys are optional — the app skips steps whose keys are missing. Here's what each key unlocks:

| Service | Tier | What it adds | Get it |
|---|---|---|---|
| **Google Gemini** | 🟡 Key | AI conflict resolution, final metadata cleanup | [aistudio.google.com](https://aistudio.google.com/app/apikey) — Free |
| **Spotify** | 🟡 Key | BPM, musical key, studio album filtering, 640px art | [developer.spotify.com](https://developer.spotify.com/dashboard) — Free |
| **Last.fm** | 🟡 Key | Community genre tags and subgenres | [last.fm/api](https://www.last.fm/api/account/create) — Free |
| **Discogs** | 🟡 Key | Physical release dates (vinyl/CD), artwork fallback | [discogs.com/settings/developers](https://www.discogs.com/settings/developers) — Free |
| **Genius** | 🟡 Key | Lyrics fallback when LRCLIB has none | [genius.com/api-clients](https://genius.com/api-clients) — Free |
| **AcoustID** | 🟢 Free | Audio fingerprinting (public key included) | [acoustid.org](https://acoustid.org) |
| **TheAudioDB** | 🟢 Free | Genre and artwork (public key `2` included) | [theaudiodb.com](https://www.theaudiodb.com) |
| **MusicBrainz** | 🟢 Free | Text search (no key needed) | — |
| **iTunes** | 🟢 Free | Apple catalog, 1000px artwork (no key needed) | — |
| **LRCLIB** | 🟢 Free | Synced/plain lyrics (no key needed) | — |
| **VGMdb** | 🟢 Free | Game/anime OST metadata (no key needed) | — |

---

## ⚙️ Pipeline Presets

The **Settings** tab has three ready-to-use pipeline configurations:

### 🆓 Free Tier *(Zero setup)*
Uses only APIs that require no key. Great for testing or quick tagging.

**Steps:** AcoustID → MusicBrainz → iTunes → VGMdb → Cover Art Archive → LRCLIB

### 🔑 Personal API *(Recommended)*
Adds genre enrichment and AI conflict resolution. All keys are free to obtain.

**Additional steps:** TheAudioDB + Last.fm + Discogs + Genius + **Gemini AI Referee**

**Keys needed:** Gemini, Last.fm, Discogs, Genius

### 🚀 Full Stack *(Best results)*
Everything enabled including Spotify for BPM/Key data and the Gemini Final Aggregator.

**Keys needed:** All of the above + Spotify Client ID/Secret

You can also fine-tune individual steps in the pipeline list — enable/disable and reorder them as you like.

---

## 🖥 Using the App

### Scanning & Tagging

1. **Enter a directory path** in the scanner and click **Scan**
2. **Click a track** in the file list to select it
3. Click **Auto Match** to run the identification pipeline
4. The right panel switches to **Verify Proposed Metadata** — review changes field by field, check/uncheck what to apply
5. Click **Apply Selected Tags** to write the tags (and optionally rename the file)
6. To edit manually, use **Save Changes** after tweaking the form fields

### File Organization

Enable **Auto-organize files on save** in Settings and configure a rename pattern. Available tokens:

| Token | Example output |
|---|---|
| `{artist}` | `Jeff Beck` |
| `{album}` | `Blow by Blow` |
| `{year}` | `1975` |
| `{track_number:02d}` | `05` (zero-padded) |
| `{title}` | `Cause We've Ended as Lovers` |

Example pattern: `{artist}/{album} ({year})/{track_number:02d} - {title}`

### Transcoder

Switch to the **Transcoder** tab to convert audio files to a different format. Supports: MP3, FLAC, M4A, OGG, OPUS. Select bitrate and optionally delete the source file after conversion.

---

## 🔒 Security

- **No keys are ever committed to Git.** `backend/.env` is explicitly listed in `.gitignore`.
- **No telemetry.** The app makes no network requests except to the music metadata APIs you've configured.
- **Keys stay local.** Your `backend/.env` is only ever read by your local Python process.
- If you fork or clone this repo, copy `.env.example` → `.env` and add your own keys.

> ⚠️ **Never share your `backend/.env` file.** It contains your private API credentials.

---

## 🛠 Development

### Running tests

```bash
cd backend
python -m pytest tests/
```

### Building the frontend for production

```bash
cd frontend
npm run build
# Output is in frontend/dist/
```

### Backend API reference

| Endpoint | Method | Description |
|---|---|---|
| `/api/scan` | GET | Scan a directory and return audio files |
| `/api/identify` | POST | Run the metadata identification pipeline |
| `/api/write-tags` | POST | Write tags and optionally rename/move the file |
| `/api/convert` | POST | Transcode audio to a different format |
| `/api/gemini/config` | GET/POST | Read/write Gemini model configuration |
| `/api/gemini/models` | GET | List available Gemini models |
| `/api/gemini/test-model` | POST | Test a specific model's availability |

---

## 📋 Requirements

### Backend (`backend/requirements.txt`)

- `fastapi`, `uvicorn` — web server
- `mutagen` — reading/writing audio tags
- `requests`, `httpx` — HTTP clients
- `pyacoustid`, `chromaprint` — audio fingerprinting
- `google-generativeai` — Gemini AI
- `python-dotenv` — environment variable loading
- `pydub`, `ffmpeg-python` — audio conversion

### Frontend

- React 18, Vite 5
- `lucide-react` — icons
- Vanilla CSS (no Tailwind framework dependency)

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Commit your changes: `git commit -m 'feat: add my feature'`
4. Push to the branch: `git push origin feat/my-feature`
5. Open a Pull Request

Please make sure:
- No API keys or secrets are included in your commit
- The frontend builds cleanly (`npm run build`)
- New backend routes follow the existing FastAPI patterns in `main.py`

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">Built with ❤️ for music lovers who want perfect tags.</p>
