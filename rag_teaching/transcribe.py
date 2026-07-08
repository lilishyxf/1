"""Local audio/video transcription with faster-whisper."""

from __future__ import annotations

import os

from asr_normalizer import build_asr_initial_prompt
import config

if config.HF_MIRROR:
    os.environ.setdefault("HF_ENDPOINT", config.HF_MIRROR)

_model = None


def _get_model():
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:
            raise RuntimeError(
                "Missing dependency faster-whisper. Install it to enable audio/video ingestion."
            ) from e
        print(f"Loading whisper-{config.WHISPER_MODEL} transcription model...")
        _model = WhisperModel(
            config.WHISPER_MODEL,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
        )
    return _model


def transcribe(path: str, extra_terms=None) -> str:
    model = _get_model()
    segments, _info = model.transcribe(
        path,
        language="zh",
        task="transcribe",
        initial_prompt=build_asr_initial_prompt(source_path=path, extra_terms=extra_terms),
    )
    return "".join(seg.text for seg in segments).strip()
