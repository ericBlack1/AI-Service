"""Transcription module constants."""

ALLOWED_AUDIO_EXTENSIONS: frozenset[str] = frozenset({".wav", ".m4a", ".mp3", ".opus"})

ALLOWED_AUDIO_FORMATS: frozenset[str] = frozenset({"wav", "m4a", "mp3", "opus"})

WHISPER_MODEL_VERSION = "faster-whisper-1.0"
