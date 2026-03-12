"""
Alex — IELTS Speaking Examiner
Entry point. Wires together: GUI ↔ ExamManager ↔ SpeechRecognizer ↔ Speaker

Signal flow:
  1. User clicks Start  →  exam.start()
  2. exam._ask_current() emits tag="listening" into mq
  3. listening_monitor thread (here) catches that signal via threading.Event
  4. SpeechRecognizer.listen() records mic until silence
  5. Transcript passed to exam.handle_answer()
  6. exam evaluates, advances, emits next question → back to step 2
  7. After Part 3 final answer → exam emits tag="result" → GUI shows band card
"""

import queue
import threading
from config            import Config
from speaker           import Speaker
from speech_recognizer import SpeechRecognizer
from exam_manager      import ExamManager
from gui               import GUI


def main():
    config     = Config()
    mq         = queue.Queue()
    speaker    = Speaker(config)
    recognizer = SpeechRecognizer(config)
    exam       = ExamManager(config, speaker, mq)

    # ── Listening monitor ──────────────────────────────────────────────────
    # Runs in its own thread. Waits for exam to signal it's ready for mic input,
    # then captures the answer and hands it back.
    listening_event = threading.Event()

    def _intercept_listening(item):
        """Called whenever exam emits a message — set event on 'listening' tag."""
        if isinstance(item, dict) and item.get("tag") == "listening":
            listening_event.set()

    # Wrap queue.put so we can intercept without touching ExamManager
    _original_put = mq.put
    def _patched_put(item, block=True, timeout=None):
        _intercept_listening(item)
        return _original_put(item, block, timeout)
    mq.put = _patched_put

    def listening_monitor():
        import time
        while True:
            listening_event.wait()          # block until exam signals "listening"
            listening_event.clear()
            if exam.active:
                text = recognizer.listen()  # blocks until user finishes speaking
                if text and exam.active:
                    exam.handle_answer(text)
            time.sleep(0.05)

    threading.Thread(target=listening_monitor, daemon=True, name="ListeningMonitor").start()

    # ── GUI callbacks ──────────────────────────────────────────────────────
    def on_start():
        exam.start()

    def on_stop():
        exam.stop()

    def on_answer(text: str):
        """Text-input fallback (user types instead of speaking)."""
        if exam.active:
            # Cancel any pending mic listen — clear event so mic thread resets
            listening_event.clear()
            exam.handle_answer(text)

    # ── Launch ─────────────────────────────────────────────────────────────
    gui = GUI(
        config=config,
        on_start=on_start,
        on_stop=on_stop,
        on_answer=on_answer,
        message_queue=mq,
    )
    gui.run()   # blocks until window closed


if __name__ == "__main__":
    main()