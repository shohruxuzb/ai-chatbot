"""
ExamManager: Orchestrates Alex's full IELTS Speaking exam.

Flow:
  1. Alex introduces himself and the exam structure
  2. Questions generated in background (Groq LLaMA)
  3. Part 1 — 4 personal questions (emotion tracker ON per question)
  4. Part 2 — 1 cue card long-turn (emotion tracker ON)
  5. Part 3 — 3 discussion questions (emotion tracker ON)
  6. All 3 parts evaluated simultaneously with emotion data
  7. Weighted final score delivered — spoken + visual band card

Alex never gives feedback mid-exam. He just acknowledges and moves on,
exactly like a real IELTS examiner.
"""

import threading
import queue
from config import Config
from question_generator import QuestionGenerator
from evaluator import Evaluator
from emotion_tracker import EmotionTracker
from speaker import Speaker


# ── Alex's speaking lines ─────────────────────────────────────────────────────

INTRO = (
    "Good morning. My name is Alex, and I'll be your IELTS Speaking examiner today. "
    "This test has three parts. In Part 1, I'll ask you some questions about yourself. "
    "In Part 2, you'll speak on a topic for one to two minutes. "
    "In Part 3, we'll have a discussion on some abstract questions. "
    "Please speak as naturally as you can. I'll be noting things as we go. "
    "Let's begin with Part 1."
)

PART2_LEAD = (
    "Right. Now let's move on to Part 2. "
    "I'm going to give you a topic to talk about. "
    "You have one minute to think, then please speak for one to two minutes. "
    "Here is your topic."
)

PART3_LEAD = (
    "Thank you. We'll now move on to Part 3. "
    "I'd like to ask you some more general questions related to what we've been discussing."
)

WRAP_UP = (
    "That's the end of the speaking test. "
    "Please give me one moment while I prepare your feedback."
)

# Neutral acknowledgement phrases (rotated to avoid repetition)
ACK_PHRASES = [
    "Thank you.",
    "Right, okay.",
    "I see.",
    "Good.",
    "Thank you for that.",
    "Okay.",
    "Thank you, moving on.",
]


class ExamManager:
    def __init__(self, config: Config, speaker: Speaker, message_queue: queue.Queue):
        self.config    = config
        self.speaker   = speaker
        self.q         = message_queue
        self.gen       = QuestionGenerator(config)
        self.evaluator = Evaluator(config)
        self.tracker   = EmotionTracker(config)

        self._active        = False
        self._questions     = None    # {"part1":[], "part2":"", "part3":[]}
        self._answers       = {1: [], 2: [], 3: []}   # part -> list of answer strings
        self._emotion_data  = {1: [], 2: [], 3: []}   # part -> list of emotion results
        self._current_part  = 0
        self._current_q_idx = 0       # index within current part
        self._ack_idx       = 0
        self._lock          = threading.Lock()

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def active(self) -> bool:
        return self._active

    def start(self):
        """Begin exam: Alex introduces himself, questions generated in background."""
        with self._lock:
            self._active        = True
            self._questions     = None
            self._answers       = {1:[], 2:[], 3:[]}
            self._emotion_data  = {1:[], 2:[], 3:[]}
            self._current_part  = 0
            self._current_q_idx = 0
            self._ack_idx       = 0

        self._emit("alex", INTRO, tag="intro")
        self.speaker.speak_blocking(INTRO)

        # Generate questions while Alex is speaking
        threading.Thread(target=self._prepare_questions, daemon=True).start()

    def stop(self):
        with self._lock:
            self._active = False
        self.tracker.stop()

    def handle_answer(self, text: str):
        """Called when user finishes speaking/typing an answer."""
        if not self._active:
            return
        # Stop emotion tracking for this answer
        emotion_result = self.tracker.stop(
            question=self._current_question_text(),
            part=self._current_part
        )
        if emotion_result:
            self._emotion_data[self._current_part].append(emotion_result)

        self._answers[self._current_part].append(text)
        self._emit("user", text, tag="answer")

        # Advance
        threading.Thread(target=self._advance, daemon=True).start()

    # ── Internal flow ─────────────────────────────────────────────────────────

    def _prepare_questions(self):
        self._emit("system", "Preparing your exam questions...", tag="system")
        self._questions = self.gen.generate_all()
        self._emit("system", "Questions ready.", tag="system")
        self._start_part1()

    def _start_part1(self):
        self._current_part  = 1
        self._current_q_idx = 0
        self._emit("part_header", "Part 1 — Personal Questions", tag="part_header")
        self._ask_current()

    def _start_part2(self):
        self._current_part  = 2
        self._current_q_idx = 0
        self._emit("alex", PART2_LEAD, tag="transition")
        self.speaker.speak_blocking(PART2_LEAD)
        self._emit("part_header", "Part 2 — Long Turn", tag="part_header")
        self._ask_current()

    def _start_part3(self):
        self._current_part  = 3
        self._current_q_idx = 0
        self._emit("alex", PART3_LEAD, tag="transition")
        self.speaker.speak_blocking(PART3_LEAD)
        self._emit("part_header", "Part 3 — Discussion", tag="part_header")
        self._ask_current()

    def _ask_current(self):
        """Emit the current question, start emotion tracker, wait for answer."""
        q_text = self._current_question_text()
        part   = self._current_part
        q_num  = self._current_q_idx + 1
        total  = self._part_total(part)

        self._emit("question", q_text, tag="question", q_num=q_num, part=part, total=total)
        self.speaker.speak_blocking(q_text)

        # Start emotion tracking AFTER speaking the question (user is now answering)
        self.tracker.start()

        # Signal GUI: start mic listening
        self._emit("system", "listening", tag="listening")

    def _advance(self):
        """Move to next question or part."""
        part  = self._current_part
        q_idx = self._current_q_idx
        total = self._part_total(part)

        if q_idx + 1 < total:
            # More questions in this part
            self._current_q_idx += 1
            ack = ACK_PHRASES[self._ack_idx % len(ACK_PHRASES)]
            self._ack_idx += 1
            self._emit("alex", ack, tag="ack")
            self.speaker.speak_blocking(ack)
            self._ask_current()
        else:
            # End of part
            if part == 1:
                self._start_part2()
            elif part == 2:
                self._start_part3()
            elif part == 3:
                self._finish()

    def _finish(self):
        self._emit("alex", WRAP_UP, tag="wrap_up")
        self.speaker.speak_blocking(WRAP_UP)
        self._emit("system", "Calculating scores...", tag="scoring")

        threading.Thread(target=self._generate_results, daemon=True).start()

    def _generate_results(self):
        qs  = self._questions
        ans = self._answers
        emo = self._emotion_data

        # Evaluate each part
        def _avg_emotion(emo_list):
            return emo_list[0] if len(emo_list) == 1 else (emo_list[-1] if emo_list else None)

        p1 = self.evaluator.evaluate_part(
            part=1,
            questions=qs["part1"],
            answers=ans[1],
            emotion_data=_avg_emotion(emo[1])
        )
        p2 = self.evaluator.evaluate_part(
            part=2,
            questions=[qs["part2"]],
            answers=ans[2],
            emotion_data=_avg_emotion(emo[2])
        )
        p3 = self.evaluator.evaluate_part(
            part=3,
            questions=qs["part3"],
            answers=ans[3],
            emotion_data=_avg_emotion(emo[3])
        )

        final = self.evaluator.aggregate([p1, p2, p3])

        # Build Alex's spoken summary
        spoken = self._build_spoken_summary(final)

        self._emit("result", spoken, tag="result",
                   final=final, parts=[p1, p2, p3])
        self.speaker.speak(spoken)

        with self._lock:
            self._active = False

    def _build_spoken_summary(self, final: dict) -> str:
        band    = final.get("overall_band", "—")
        fluency = final.get("fluency",      "—")
        vocab   = final.get("vocabulary",   "—")
        grammar = final.get("grammar",      "—")
        coaching = final.get("emotion_coaching", [])

        strengths = final.get("strengths", [])
        s_str = strengths[0] if strengths else "a good effort overall"

        tips = final.get("weaknesses", [])
        t_str = tips[0] if tips else "continuing to practise regularly"

        speech = (
            f"Thank you. Your overall IELTS Speaking band is {band}. "
            f"Your fluency score is {fluency}, vocabulary {vocab}, and grammar {grammar}. "
            f"One thing you did well was {s_str}. "
            f"To improve, I'd recommend {t_str}. "
        )
        if coaching:
            speech += coaching[0] + " "
        speech += "Good luck with your IELTS preparation."
        return speech

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _current_question_text(self) -> str:
        if not self._questions:
            return ""
        part  = self._current_part
        q_idx = self._current_q_idx
        if part == 1:
            return self._questions["part1"][q_idx]
        elif part == 2:
            return self._questions["part2"]
        elif part == 3:
            return self._questions["part3"][q_idx]
        return ""

    def _part_total(self, part: int) -> int:
        if part == 1: return self.config.PART1_QUESTION_COUNT
        if part == 2: return 1
        if part == 3: return self.config.PART3_QUESTION_COUNT
        return 0

    def _emit(self, role: str, text: str, tag: str = "", **kwargs):
        self.q.put({"role": role, "text": text, "tag": tag, **kwargs})