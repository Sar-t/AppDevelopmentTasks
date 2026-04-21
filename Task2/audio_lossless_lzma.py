#!/usr/bin/env python3
"""Lossless audio byte compressor/decompressor using LZMA (max preset).

This tool preserves every byte exactly, so it works with WAV, MP3, OGG,
and any other audio container/codec as raw binary data.

Usage:
  python audio_lossless_lzma.py compress input_audio.ext output_audio.alz
  python audio_lossless_lzma.py decompress input_audio.alz restored_audio.ext
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import pathlib
import struct
import sys
from typing import Any

MAGIC = b"ALZ1"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compress_bytes(raw: bytes, original_name: str = "input.bin") -> tuple[bytes, dict[str, Any]]:
    meta = {
        "original_name": original_name,
        "original_suffix": pathlib.Path(original_name).suffix,
        "original_size": len(raw),
        "sha256": sha256_hex(raw),
    }
    meta_bytes = json.dumps(meta, separators=(",", ":")).encode("utf-8")
    compressed_payload = lzma.compress(raw, format=lzma.FORMAT_XZ, preset=9 | lzma.PRESET_EXTREME)

    container = MAGIC + struct.pack(">I", len(meta_bytes)) + meta_bytes + compressed_payload
    return container, meta


def decompress_bytes(container: bytes) -> tuple[bytes, dict[str, Any]]:
    if len(container) < 8 or container[:4] != MAGIC:
        raise ValueError("Invalid .alz file: missing ALZ1 header")

    meta_len = struct.unpack(">I", container[4:8])[0]
    if len(container) < 8 + meta_len:
        raise ValueError("Invalid .alz file: truncated metadata")

    meta_bytes = container[8 : 8 + meta_len]
    payload = container[8 + meta_len :]

    meta = json.loads(meta_bytes.decode("utf-8"))
    raw = lzma.decompress(payload, format=lzma.FORMAT_XZ)

    expected_size = int(meta.get("original_size", -1))
    if expected_size != len(raw):
        raise ValueError(
            f"Size mismatch after decompression: expected {expected_size}, got {len(raw)}"
        )

    digest = sha256_hex(raw)
    expected_digest = meta.get("sha256", "")
    if digest != expected_digest:
        raise ValueError("SHA-256 mismatch: restored bytes do not match original")

    return raw, meta


def compress_file(input_path: pathlib.Path, output_path: pathlib.Path) -> None:
    raw = input_path.read_bytes()
    container, meta = compress_bytes(raw, original_name=input_path.name)
    output_path.write_bytes(container)

    payload_size = len(container) - 8 - len(json.dumps(meta, separators=(",", ":")).encode("utf-8"))
    ratio = (len(raw) / payload_size) if payload_size else 0.0
    print(f"Compressed: {input_path}")
    print(f"Output:     {output_path}")
    print(f"Original:   {len(raw)} bytes")
    print(f"Compressed: {payload_size} bytes")
    print(f"Ratio:      {ratio:.3f}:1")
    print(f"SHA-256:    {meta['sha256']}")


def decompress_file(input_path: pathlib.Path, output_path: pathlib.Path) -> None:
    packed = input_path.read_bytes()
    raw, _meta = decompress_bytes(packed)
    digest = sha256_hex(raw)

    output_path.write_bytes(raw)

    print(f"Decompressed: {input_path}")
    print(f"Output:       {output_path}")
    print(f"Bytes:        {len(raw)}")
    print(f"SHA-256:      {digest}")
    print("Integrity:    OK (exact byte match)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lossless audio byte compression/decompression with max LZMA"
    )
    parser.add_argument("mode", choices=["compress", "decompress"])
    parser.add_argument("input", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if not args.input.exists() or not args.input.is_file():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    try:
        if args.mode == "compress":
            compress_file(args.input, args.output)
        else:
            decompress_file(args.input, args.output)
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
