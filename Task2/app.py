from __future__ import annotations

import io
from datetime import datetime
from uuid import uuid4

from flask import Flask, render_template, request, send_file

from audio_lossless_lzma import compress_bytes, decompress_bytes, sha256_hex

MAX_FILE_BYTES = 50 * 1024 * 1024

app = Flask(__name__, template_folder=".")
DOWNLOAD_CACHE: dict[str, tuple[bytes, str, str]] = {}


def build_error(message: str):
    return render_template(
        "index.html",
        error=message,
        result=None,
        now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.get("/")
def home():
    return render_template(
        "index.html",
        error=None,
        result=None,
        now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


def cache_download(payload: bytes, file_name: str, mime_type: str) -> str:
    token = uuid4().hex
    DOWNLOAD_CACHE[token] = (payload, file_name, mime_type)
    # Keep cache bounded to avoid unbounded memory growth.
    while len(DOWNLOAD_CACHE) > 25:
        DOWNLOAD_CACHE.pop(next(iter(DOWNLOAD_CACHE)))
    return token


@app.post("/compress")
def compress_route():
    file = request.files.get("audio_file")
    if not file or not file.filename:
        return build_error("Please choose an audio file first.")

    raw = file.read()
    if not raw:
        return build_error("Uploaded file is empty.")
    if len(raw) > MAX_FILE_BYTES:
        return build_error("File too large. Maximum allowed size is 50 MB.")

    try:
        container, meta = compress_bytes(raw, original_name=file.filename)
        restored, _ = decompress_bytes(container)
    except Exception as exc:  # noqa: BLE001
        return build_error(f"Compression failed: {exc}")

    if restored != raw:
        return build_error("Internal integrity check failed after compression.")

    ratio = (len(raw) / len(container)) if len(container) else 0.0
    output_name = f"{file.filename}.alz"
    token = cache_download(container, output_name, "application/octet-stream")

    return render_template(
        "index.html",
        error=None,
        result={
            "mode": "compress",
            "original_name": file.filename,
            "output_name": output_name,
            "original_size": len(raw),
            "output_size": len(container),
            "ratio": f"{ratio:.3f}:1",
            "sha256": meta["sha256"],
            "integrity": "OK",
            "download_token": token,
        },
        now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.post("/decompress")
def decompress_route():
    file = request.files.get("alz_file")
    if not file or not file.filename:
        return build_error("Please choose an .alz file first.")

    packed = file.read()
    if not packed:
        return build_error("Uploaded file is empty.")
    if len(packed) > MAX_FILE_BYTES:
        return build_error("File too large. Maximum allowed size is 50 MB.")

    try:
        raw, meta = decompress_bytes(packed)
    except Exception as exc:  # noqa: BLE001
        return build_error(f"Decompression failed: {exc}")

    output_name = meta.get("original_name") or "restored_audio.bin"
    ratio = (meta.get("original_size", 0) / len(packed)) if len(packed) else 0.0
    token = cache_download(raw, output_name, "application/octet-stream")

    return render_template(
        "index.html",
        error=None,
        result={
            "mode": "decompress",
            "original_name": file.filename,
            "output_name": output_name,
            "original_size": len(packed),
            "output_size": len(raw),
            "ratio": f"{ratio:.3f}:1",
            "sha256": sha256_hex(raw),
            "integrity": "OK",
            "download_token": token,
        },
        now=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.get("/download/<token>")
def download_by_token(token: str):
    record = DOWNLOAD_CACHE.get(token)
    if not record:
        return build_error("Download token expired. Please run the operation again.")

    payload, file_name, mime_type = record
    return send_file(
        io.BytesIO(payload),
        as_attachment=True,
        download_name=file_name,
        mimetype=mime_type,
    )


if __name__ == "__main__":
    app.run(debug=True)
