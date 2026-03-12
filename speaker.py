"""
Speaker: Text-to-speech via gTTS (Google TTS) — free, no account, works everywhere.
Fallback: pyttsx3 (offline)
"""

import threading
import traceback
import tempfile
import os
from config import Config


class Speaker:
    def __init__(self, config: Config):
        self.config = config
        self._lock  = threading.Lock()
        self._tts   = None
        self._check_gtts()

    def _check_gtts(self):
        try:
            from gtts import gTTS
            print("Speaker: gTTS ready ✓")
        except ImportError:
            print("Speaker: gTTS not installed. Run: pip install gtts")
            self._init_pyttsx3()

    def _init_pyttsx3(self):
        try:
            import pyttsx3
            self._tts = pyttsx3.init()
            self._tts.setProperty("rate", 165)
            print("Speaker: pyttsx3 fallback ready")
        except Exception as e:
            print(f"Speaker: pyttsx3 also unavailable ({e})")

    def speak(self, text: str):
        """Non-blocking TTS."""
        threading.Thread(target=self._speak_sync, args=(text,), daemon=True).start()

    def speak_blocking(self, text: str):
        """Blocking TTS — exam flow waits for Alex to finish."""
        self._speak_sync(text)

    def _speak_sync(self, text: str):
        with self._lock:
            if self._tts:
                self._speak_pyttsx3(text)
            else:
                self._speak_gtts(text)

    def _speak_gtts(self, text: str):
        try:
            from gtts import gTTS
            tmp_path = tempfile.mktemp(suffix=".mp3")

            tts = gTTS(text=text, lang="en", tld="co.uk")  # British accent
            tts.save(tmp_path)
            self._play_audio(tmp_path)
        except Exception as e:
            print(f"gTTS error: {e}")
            traceback.print_exc()
            # try pyttsx3 as last resort
            self._init_pyttsx3()
            if self._tts:
                self._speak_pyttsx3(text)

    def _play_audio(self, tmp_path: str):
        try:
            # Primary: playsound
            try:
                from playsound import playsound
                playsound(tmp_path, block=True)
                return
            except Exception as e:
                print(f"playsound error: {e}")

            # Fallback: Windows PowerShell
            try:
                import subprocess
                subprocess.run(
                    ["powershell", "-c",
                     f"(New-Object Media.SoundPlayer '{tmp_path}').PlaySync()"],
                    check=True, capture_output=True
                )
                return
            except Exception as e:
                print(f"PowerShell audio error: {e}")
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    def _speak_pyttsx3(self, text: str):
        try:
            self._tts.say(text)
            self._tts.runAndWait()
        except Exception as e:
            print(f"pyttsx3 speak error: {e}")