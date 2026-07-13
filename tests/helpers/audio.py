"""Create synthetic audio files for tests."""

from __future__ import annotations

import struct
import wave
from pathlib import Path


def create_silent_wav(
    path: Path,
    *,
    duration_seconds: float = 1.0,
    sample_rate: int = 16_000,
) -> None:
    """Write a minimal valid mono PCM WAV file."""
    frame_count = int(duration_seconds * sample_rate)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        silent_frame = struct.pack("<h", 0)
        wav_file.writeframes(silent_frame * frame_count)


def create_large_wav(path: Path, *, size_bytes: int = 512_000) -> None:
    """Write a WAV file whose payload reaches the requested byte size."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header_size = 44
    payload_bytes = max(size_bytes - header_size, 1024)
    sample_rate = 16_000
    frame_count = payload_bytes // 2
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"\x00\x00" * frame_count)
