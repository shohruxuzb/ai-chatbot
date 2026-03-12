"""
Config for Alex — IELTS Speaking Examiner.
"""

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    EXAMINER_NAME: str = "Alex"

    # ── API Keys ──────────────────────────────────────────────────────────
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")

    # ── LLM (OpenRouter — free models, works everywhere) ──────────────────
    LLM_MODEL: str = "google/gemma-3-12b-it:free"

    # ── STT (Whisper local via faster-whisper) ────────────────────────────
    WHISPER_MODEL: str = "base"   # tiny/base/small/medium — base is fast enough

    # ── Camera / Emotion ──────────────────────────────────────────────────
    CAMERA_INDEX:      int  = int(os.getenv("CAMERA_INDEX", "0"))
    EMOTION_MODEL:     str  = "enet_b0_8_best_afew"
    FRAMES_TO_AVERAGE: int  = 5
    ENABLE_EMOTION:    bool = os.getenv("ENABLE_EMOTION", "true").lower() == "true"

    # ── Exam Structure ────────────────────────────────────────────────────
    PART1_QUESTION_COUNT: int = 5
    PART3_QUESTION_COUNT: int = 3