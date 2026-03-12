"""
Quick test — checks all services before running the full app.
Run: python test_services.py
"""

import os
from dotenv import load_dotenv
load_dotenv()

KEY = os.getenv("OPENROUTER_API_KEY", "")

print("=" * 50)
print("Alex — Service Check")
print("=" * 50)

# ── 1. OpenRouter LLM ─────────────────────────────────
print("\n[1/3] Testing OpenRouter LLM...")
try:
    from openai import OpenAI
    client = OpenAI(api_key=KEY, base_url="https://openrouter.ai/api/v1")
    resp = client.chat.completions.create(
        model="google/gemma-3-12b-it:free",
        messages=[{"role": "user", "content": "Say exactly: LLM OK"}],
        max_tokens=10,
    )
    print(f"  ✓ LLM works: {resp.choices[0].message.content.strip()}")
except Exception as e:
    print(f"  ✗ LLM failed: {e}")

# ── 2. gTTS ───────────────────────────────────────────
print("\n[2/3] Testing gTTS (text-to-speech)...")
try:
    from gtts import gTTS
    import tempfile, os as _os
    tmp_path = tempfile.mktemp(suffix=".mp3")   # mktemp avoids file lock
    tts = gTTS(text="Hello, I am Alex.", lang="en", tld="co.uk")
    tts.save(tmp_path)
    size = _os.path.getsize(tmp_path)
    _os.remove(tmp_path)
    print(f"  ✓ gTTS works: generated {size} bytes of audio")
except Exception as e:
    print(f"  ✗ gTTS failed: {e}")

# ── 3. faster-whisper ─────────────────────────────────
print("\n[3/3] Testing faster-whisper (speech recognition)...")
try:
    from faster_whisper import WhisperModel
    print("  Loading 'base' model...")
    model = WhisperModel("base", device="cpu", compute_type="int8")
    print("  ✓ Whisper loaded successfully")
except Exception as e:
    print(f"  ✗ Whisper failed: {e}")

print("\n" + "=" * 50)
print("Done. Fix any ✗ above before running main.py")
print("=" * 50)