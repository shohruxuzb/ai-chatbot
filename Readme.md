# Alex — IELTS Speaking Examiner

Alex is a desktop AI that conducts a real IELTS Speaking test.
He talks to you, listens to your answers, watches your face via camera,
and gives you a full band score report at the end.

---

## What Alex does

- **Talks like a real examiner** — uses ElevenLabs British voice, natural pacing, neutral acknowledgements
- **Follows the real IELTS structure** — Part 1 (4 personal Qs) → Part 2 (cue card, 1–2 min) → Part 3 (3 discussion Qs)
- **Generates fresh questions every time** — Groq LLaMA, deduplication across sessions
- **Watches you via webcam** — emotion tracking (HSEmotion + MediaPipe iris) per question
- **Scores with emotion adjustment** — nervousness reduces fluency score, confidence boosts it
- **No mid-exam feedback** — Alex only says "Thank you" and moves on, just like a real test
- **Full band report at the end** — Fluency, Vocabulary, Grammar, Pronunciation, Overall (0–9), Delivery Score, coaching tips

---

## File structure

```
Alex/
├── main.py              # Entry point — wires everything
├── config.py            # Settings from .env
├── exam_manager.py      # Exam flow orchestrator (Alex's brain)
├── question_generator.py# Groq LLaMA question generation (from ai-speaking)
├── evaluator.py         # Groq LLaMA IELTS scoring + emotion adjustment (from ai-speaking)
├── emotion_tracker.py   # Webcam emotion + gaze tracking (from ai-speaking)
├── speaker.py           # ElevenLabs TTS (with pyttsx3 fallback)
├── speech_recognizer.py # Groq Whisper STT (silence-detection recording)
├── gui.py               # Desktop UI: chat + live emotion + band score card
├── wakeword_listener.py # Porcupine wake word (optional, from AXIOM)
├── requirements.txt
└── .env.example
```

---

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure keys
cp .env.example .env
# Edit .env — add GROQ_API_KEY and ELEVENLABS_API_KEY

# 3. Run
python main.py
```

---

## How a session works

1. Click **▶ Start Exam** — Alex greets you and explains the format
2. Questions are generated in the background (takes ~5 seconds)
3. Alex asks each question out loud — camera starts tracking your face
4. Speak your answer naturally — Alex records it via microphone (auto-stops on silence)
5. Or type your answer in the bottom input box (for testing)
6. Alex says "Thank you" and moves to the next question
7. After 8 questions total, Alex says "That's the end of the speaking test"
8. Groq LLaMA scores your answers + adjusts for emotion data from camera
9. Alex reads your feedback aloud, band scores appear in the right panel

---

## Emotion scoring

Each answer is recorded with:
- **Dominant emotion** per second (HSEmotion ONNX model)
- **Eye contact %** (MediaPipe iris landmarks)
- **Delivery score** = confidence × 0.5 + neutrality × 0.3 + eye contact × 0.2

This adjusts the **Fluency** band score:
- Nervous > 70% → −1.0 band
- Nervous > 50% → −0.5 band
- Poor eye contact → −0.25 band
- Confident/happy majority → +0.5 band

---

## Voice options (ElevenLabs)

| Voice    | ID                        | Style            |
|----------|---------------------------|------------------|
| Daniel   | onwK4e9ZLuTAKqWW03F9      | British male (default) |
| Rachel   | 21m00Tcm4TlvDq8ikWAM      | Neutral female   |
| Dorothy  | ThT5KcBeYPX3keUQqHPh      | British female   |
| Alice    | Xb7hH8MSUJpSbSDYk0k2      | Warm GB female   |

Change `ELEVENLABS_VOICE_ID` in `.env`.

---

## Disable camera (no webcam)

```
ENABLE_EMOTION=false
```
The exam runs normally — scores are based on text only.