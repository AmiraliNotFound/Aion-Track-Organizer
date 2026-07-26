# Aion Track Archive Organizer

A premium, local web-based application designed to organize, search, transcode, and fix metadata tags for messy music downloads.

## Features

1. **Acoustic Fingerprinting**: Automatically scans sound wave signals using AcoustID + Chromaprint to identify songs even if the filename is completely scrambled (e.g. `unknown_track_12.mp3`).
2. **Prisine Tagging**: Fetches canonical title, artist, album, track number, disc number, release year, and genre from MusicBrainz.
3. **Cover Art Archive**: Resolves and embeds high-resolution cover arts directly inside the audio files.
4. **Synced Lyrics (LRC)**: Fetches and tags timed scrolling lyrics via LRCLIB. Also writes external `.lrc` sidecars.
5. **Universal Audio Transcoder**: Batch converts music files between formats (MP3, FLAC, M4A, WAV, OGG) using FFmpeg, automatically copying all tag metadata to the converted outputs.
6. **Optional Folder Reorganization**: Automatically moves and renames files based on a template of your choice (e.g. `{Artist}/{Album} ({Year})/{Track} - {Title}.ext`).
7. **Gemini Assistant Fallback**: Integrates Google Gemini API to extract clean tags from extremely noisy filenames when standard web databases fail.

## Technology Stack

* **Backend**: FastAPI, Mutagen (tagging), pyacoustid (fingerprinting), Requests (HTTP client), Python 3.14
* **Frontend**: React, Vite, Lucide Icons, Glassmorphic Vanilla CSS styling

## Prerequisites

1. **Python 3.10+**: Ensure Python is on your system PATH.
2. **Node.js**: Installed for the Vite development server.
3. **FFmpeg**: Configured on system PATH for audio transcoding capabilities.

## Setup & Startup

### Easy Startup (Windows PowerShell)

In your terminal, simply execute:
```powershell
./start.ps1
```
This script will boot both the backend FastAPI server and the frontend React app, and open the web dashboard in your default browser at `http://localhost:5173`.

### Manual Startup

If you prefer starting components manually:

#### 1. Backend Service
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 8000
```

#### 2. Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

## Configuration

Create a `backend/.env` file to customize settings:
```ini
# Required only if using the AI extractor chat panel
GEMINI_API_KEY=your_gemini_api_key_here

# Optional: override default AcoustID client key
ACOUSTID_CLIENT_KEY=8Wa5ZCcZ
```
