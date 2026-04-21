# Task2: Lossless Audio Compression (Python Web App)

This task is Python-only and runs as a web app (Flask backend).

## Web app mode (recommended)

Install dependency:

```powershell
pip install flask
```

Start the server:

```powershell
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

Features:
- Upload audio and compress to `.alz`.
- Upload `.alz` and restore original audio bytes.
- Integrity checks are performed in Python with SHA-256.

## Command-line mode (optional)

Use [audio_lossless_lzma.py](audio_lossless_lzma.py).

```powershell
python audio_lossless_lzma.py compress input.wav output.alz
python audio_lossless_lzma.py decompress output.alz restored.wav
```

## Notes

- Works with WAV/MP3/OGG/FLAC/M4A and any audio file as raw bytes.
- Already compressed formats (MP3/AAC/M4A) may not shrink much.
- WAV/PCM usually compresses better.
