"""
SpeechRecognizer: Records mic via sounddevice, transcribes locally via faster-whisper.
100% offline STT — no API key, no internet needed for transcription.

Install: pip install faster-whisper sounddevice soundfile
"""

import os
import tempfile
import numpy as np

try:
    import sounddevice as sd
    import soundfile as sf
    PYAUDIO_AVAILABLE = True
    print("SpeechRecognizer: sounddevice ready ✓")
except ImportError:
    PYAUDIO_AVAILABLE = False
    print("SpeechRecognizer: run: pip install sounddevice soundfile")

try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("SpeechRecognizer: run: pip install faster-whisper")

from config import Config


class SpeechRecognizer:
    RATE              = 16000
    CHANNELS          = 1
    CHUNK_SECS        = 0.5
    SILENCE_THRESHOLD = 0.008
    MAX_SILENCE_SECS  = 2.5
    MAX_RECORD_SECS   = 120

    def __init__(self, config: Config):
        self.config = config
        self._whisper = None
        if WHISPER_AVAILABLE:
            print(f"Loading Whisper '{config.WHISPER_MODEL}' model (first run downloads it)...")
            self._whisper = WhisperModel(
                config.WHISPER_MODEL,
                device="cpu",
                compute_type="int8"   # fast on CPU
            )
            print("Whisper ready ✓")

    def listen(self) -> str | None:
        if not PYAUDIO_AVAILABLE or not WHISPER_AVAILABLE:
            return None

        print("🎙  Listening...")
        frames, silent_secs, total_secs = [], 0.0, 0.0
        chunk_frames = int(self.RATE * self.CHUNK_SECS)

        while total_secs < self.MAX_RECORD_SECS:
            chunk = sd.rec(chunk_frames, samplerate=self.RATE,
                           channels=self.CHANNELS, dtype="float32")
            sd.wait()
            frames.append(chunk)
            total_secs += self.CHUNK_SECS
            rms = float(np.sqrt(np.mean(chunk ** 2)))
            if rms < self.SILENCE_THRESHOLD:
                silent_secs += self.CHUNK_SECS
                if silent_secs >= self.MAX_SILENCE_SECS and total_secs > 1.0:
                    break
            else:
                silent_secs = 0.0

        if not frames:
            return None
        return self._transcribe(np.concatenate(frames, axis=0))

    def _transcribe(self, audio: np.ndarray) -> str | None:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            sf.write(tmp_path, audio, self.RATE)
            segments, _ = self._whisper.transcribe(
                tmp_path,
                language="en",
                initial_prompt="IELTS speaking test answer.",
            )
            text = " ".join(s.text for s in segments).strip()
            print(f"🗣  Heard: {text}")
            return text or None
        except Exception as e:
            print(f"Transcription error: {e}")
            return None
        finally:
            try: os.remove(tmp_path)
            except: pass