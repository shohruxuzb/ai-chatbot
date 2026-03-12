"""
Alex GUI — IELTS Speaking Examiner desktop app.

Layout:
 Left  panel: conversation + question display (main chat area)
 Right panel: live emotion indicator (during exam) → IELTS band card (after exam)
 Bottom bar:  Start Exam | Stop  |  text input (fallback for mic)
"""

import tkinter as tk
from tkinter import scrolledtext
import queue
import threading

# ── Palette ──────────────────────────────────────────────────────────────────
BG       = "#0d1117"
PANEL    = "#161b22"
BORDER   = "#30363d"
TEXT     = "#c9d1d9"
MUTED    = "#8b949e"
ACCENT   = "#238636"   # green — start
DANGER   = "#da3633"   # red   — stop
ALEX_COL = "#79c0ff"   # blue  — Alex speech
USER_COL = "#56d364"   # green — user speech
PART_COL = "#d2a8ff"   # purple — part headers
SYS_COL  = "#8b949e"   # grey  — system messages
BAND_COL = "#ffa657"   # orange — band scores


class GUI:
    def __init__(self, config, on_start, on_stop, on_answer, message_queue: queue.Queue):
        self.config    = config
        self.on_start  = on_start
        self.on_stop   = on_stop
        self.on_answer = on_answer
        self.q         = message_queue
        self._listening = False

        self.root = tk.Tk()
        self.root.title(f"Alex — IELTS Speaking Examiner")
        self.root.geometry("1000x680")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        self._build()
        self._poll()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self):
        # Header
        hdr = tk.Frame(self.root, bg=BG)
        hdr.pack(fill="x", padx=18, pady=(14, 4))

        tk.Label(hdr, text="Alex", font=("Segoe UI", 20, "bold"),
                 fg=ALEX_COL, bg=BG).pack(side="left")
        tk.Label(hdr, text="  IELTS Speaking Examiner",
                 font=("Segoe UI", 12), fg=MUTED, bg=BG).pack(side="left", pady=4)

        self.mode_lbl = tk.Label(hdr, text="● Ready",
                                  font=("Segoe UI", 10), fg=ACCENT, bg=BG)
        self.mode_lbl.pack(side="right")

        # ── Main area ─────────────────────────────────────────────────────────
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=18, pady=4)

        # Left: conversation
        chat_frame = tk.Frame(main, bg=PANEL, bd=0)
        chat_frame.pack(side="left", fill="both", expand=True)

        self.chat = scrolledtext.ScrolledText(
            chat_frame, wrap=tk.WORD, font=("Segoe UI", 11),
            bg=PANEL, fg=TEXT, insertbackground="white",
            relief="flat", borderwidth=0, state="disabled", padx=10, pady=8
        )
        self.chat.pack(fill="both", expand=True)

        self.chat.tag_config("alex",    foreground=ALEX_COL)
        self.chat.tag_config("alex_lbl",foreground=ALEX_COL,  font=("Segoe UI",10,"bold"))
        self.chat.tag_config("user",    foreground=USER_COL)
        self.chat.tag_config("user_lbl",foreground=USER_COL,  font=("Segoe UI",10,"bold"))
        self.chat.tag_config("part",    foreground=PART_COL,  font=("Segoe UI",11,"bold"))
        self.chat.tag_config("question",foreground="#e6edf3",  font=("Segoe UI",11))
        self.chat.tag_config("system",  foreground=SYS_COL,   font=("Segoe UI", 9,"italic"))
        self.chat.tag_config("ack",     foreground=MUTED,      font=("Segoe UI",10,"italic"))
        self.chat.tag_config("result",  foreground=BAND_COL,   font=("Segoe UI",11))
        self.chat.tag_config("divider", foreground=BORDER)

        # Right: emotion / results panel
        right = tk.Frame(main, bg=PANEL, width=240, bd=0)
        right.pack(side="right", fill="y", padx=(10, 0))
        right.pack_propagate(False)
        self._build_right(right)

        # ── Controls ──────────────────────────────────────────────────────────
        ctrl = tk.Frame(self.root, bg=PANEL, pady=8)
        ctrl.pack(fill="x", padx=18, pady=(4, 4))

        self.start_btn = tk.Button(
            ctrl, text="▶  Start Exam",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT, fg="white", relief="flat", padx=16, cursor="hand2",
            command=self._start
        )
        self.start_btn.pack(side="left", padx=(10, 6))

        self.stop_btn = tk.Button(
            ctrl, text="■  Stop",
            font=("Segoe UI", 11),
            bg="#444c56", fg=TEXT, relief="flat", padx=12, cursor="hand2",
            command=self._stop, state="disabled"
        )
        self.stop_btn.pack(side="left")

        self.status_lbl = tk.Label(ctrl, text="", fg=MUTED, bg=PANEL,
                                    font=("Segoe UI", 10))
        self.status_lbl.pack(side="left", padx=14)

        self.q_lbl = tk.Label(ctrl, text="", fg=PART_COL, bg=PANEL,
                               font=("Segoe UI", 10, "bold"))
        self.q_lbl.pack(side="right", padx=12)

        # ── Input bar ─────────────────────────────────────────────────────────
        inp = tk.Frame(self.root, bg=BG)
        inp.pack(fill="x", padx=18, pady=(0, 14))

        self.mic_lbl = tk.Label(inp, text="🎙", font=("Segoe UI", 14),
                                 fg=MUTED, bg=BG)
        self.mic_lbl.pack(side="left", padx=(0, 6))

        self.input_box = tk.Entry(
            inp, font=("Segoe UI", 12),
            bg=PANEL, fg=TEXT, insertbackground="white", relief="flat"
        )
        self.input_box.pack(side="left", fill="x", expand=True, ipady=9)
        self.input_box.bind("<Return>", self._on_send)
        self.input_box.insert(0, "Type your answer here (or use mic)...")
        self.input_box.bind("<FocusIn>", self._clear_placeholder)
        self._placeholder_active = True

        tk.Button(
            inp, text="Send", font=("Segoe UI", 11, "bold"),
            bg=ACCENT, fg="white", relief="flat", padx=16, cursor="hand2",
            command=self._on_send
        ).pack(side="right", padx=(8, 0))

    def _build_right(self, parent):
        """Right panel: shows emotion live, then band scores after exam."""

        # ── Live emotion indicator ─────────────────────────────────────────
        self.emotion_frame = tk.Frame(parent, bg=PANEL)
        self.emotion_frame.pack(fill="x", padx=10, pady=(14, 0))

        tk.Label(self.emotion_frame, text="Live Camera Feed",
                 font=("Segoe UI", 10, "bold"), fg=MUTED, bg=PANEL
                 ).pack(anchor="w")

        self.emotion_lbl = tk.Label(
            self.emotion_frame, text="—",
            font=("Segoe UI", 24), fg=MUTED, bg=PANEL
        )
        self.emotion_lbl.pack(pady=6)

        self.emotion_text = tk.Label(
            self.emotion_frame, text="Not tracking",
            font=("Segoe UI", 10), fg=MUTED, bg=PANEL, wraplength=200
        )
        self.emotion_text.pack()

        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=10, pady=10)

        # ── Band score card (hidden until exam ends) ───────────────────────
        self.score_frame = tk.Frame(parent, bg=PANEL)
        self.score_frame.pack(fill="both", expand=True, padx=10)

        tk.Label(self.score_frame, text="IELTS Band Scores",
                 font=("Segoe UI", 11, "bold"), fg=BAND_COL, bg=PANEL
                 ).pack(pady=(6, 8))

        self._band_vars = {}
        for label, key in [
            ("Fluency & Coherence", "fluency"),
            ("Lexical Resource",    "vocabulary"),
            ("Grammar & Accuracy",  "grammar"),
            ("Pronunciation",       "pronunciation"),
        ]:
            row = tk.Frame(self.score_frame, bg=PANEL)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, fg=MUTED, bg=PANEL,
                     font=("Segoe UI", 9), anchor="w", width=20).pack(side="left")
            var = tk.StringVar(value="—")
            self._band_vars[key] = var
            tk.Label(row, textvariable=var, fg=BAND_COL, bg=PANEL,
                     font=("Segoe UI", 11, "bold"), width=4).pack(side="right")

        tk.Frame(self.score_frame, bg=BORDER, height=1).pack(fill="x", pady=8)

        ov_row = tk.Frame(self.score_frame, bg=PANEL)
        ov_row.pack(fill="x")
        tk.Label(ov_row, text="Overall Band", fg=TEXT, bg=PANEL,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self._overall_var = tk.StringVar(value="—")
        tk.Label(ov_row, textvariable=self._overall_var, fg=BAND_COL, bg=PANEL,
                 font=("Segoe UI", 22, "bold")).pack(side="right")

        # Delivery score (from emotion)
        del_row = tk.Frame(self.score_frame, bg=PANEL)
        del_row.pack(fill="x", pady=(4, 0))
        tk.Label(del_row, text="Delivery Score", fg=MUTED, bg=PANEL,
                 font=("Segoe UI", 9)).pack(side="left")
        self._delivery_var = tk.StringVar(value="—")
        tk.Label(del_row, textvariable=self._delivery_var, fg="#79c0ff", bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(side="right")

        tk.Frame(self.score_frame, bg=BORDER, height=1).pack(fill="x", pady=8)

        tk.Label(self.score_frame, text="Examiner Coaching",
                 font=("Segoe UI", 9, "bold"), fg=MUTED, bg=PANEL
                 ).pack(anchor="w")

        self.coaching_box = tk.Text(
            self.score_frame, wrap=tk.WORD, font=("Segoe UI", 9),
            bg=BG, fg=TEXT, relief="flat", height=8, state="disabled"
        )
        self.coaching_box.pack(fill="both", expand=True, pady=(4, 10))

    # ── Actions ───────────────────────────────────────────────────────────────

    def _start(self):
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.mode_lbl.config(text="● Exam in progress", fg=PART_COL)
        self._reset_scores()
        threading.Thread(target=self.on_start, daemon=True).start()

    def _stop(self):
        self.on_stop()
        self._reset_exam_ui()

    def _on_send(self, event=None):
        if self._placeholder_active:
            return
        text = self.input_box.get().strip()
        if not text:
            return
        self.input_box.delete(0, tk.END)
        threading.Thread(target=self.on_answer, args=(text,), daemon=True).start()

    def _clear_placeholder(self, event=None):
        if self._placeholder_active:
            self.input_box.delete(0, tk.END)
            self._placeholder_active = False

    def _reset_exam_ui(self):
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.mode_lbl.config(text="● Ready", fg=ACCENT)
        self.q_lbl.config(text="")
        self.status_lbl.config(text="")
        self.mic_lbl.config(fg=MUTED)
        self._listening = False

    def _reset_scores(self):
        for var in self._band_vars.values():
            var.set("—")
        self._overall_var.set("—")
        self._delivery_var.set("—")
        self.coaching_box.config(state="normal")
        self.coaching_box.delete("1.0", tk.END)
        self.coaching_box.config(state="disabled")

    # ── Chat helpers ──────────────────────────────────────────────────────────

    def _chat_append(self, label: str, label_tag: str, text: str, text_tag: str):
        self.chat.config(state="normal")
        self.chat.insert(tk.END, f"\n{label}\n", label_tag)
        self.chat.insert(tk.END, f"{text}\n", text_tag)
        self.chat.config(state="disabled")
        self.chat.see(tk.END)

    def _chat_divider(self, text: str):
        self.chat.config(state="normal")
        self.chat.insert(tk.END, f"\n{'─'*52}\n", "divider")
        self.chat.insert(tk.END, f"  {text}\n", "part")
        self.chat.insert(tk.END, f"{'─'*52}\n", "divider")
        self.chat.config(state="disabled")
        self.chat.see(tk.END)

    def _chat_result(self, text: str):
        self.chat.config(state="normal")
        self.chat.insert(tk.END, f"\n{'═'*52}\n", "part")
        self.chat.insert(tk.END, "  ALEX'S FEEDBACK\n", "part")
        self.chat.insert(tk.END, f"{'═'*52}\n", "part")
        self.chat.insert(tk.END, f"{text}\n", "result")
        self.chat.config(state="disabled")
        self.chat.see(tk.END)

    # ── Score card ────────────────────────────────────────────────────────────

    def _show_scores(self, final: dict, parts: list):
        for key, var in self._band_vars.items():
            val = final.get(key)
            var.set(str(val) if val is not None else "—")
        self._overall_var.set(str(final.get("overall_band", "—")))

        # Delivery from part evaluations
        deliveries = [p.get("delivery_score") for p in parts if p.get("delivery_score")]
        if deliveries:
            avg_del = round(sum(deliveries) / len(deliveries), 1)
            self._delivery_var.set(f"{avg_del}/100")

        # Coaching notes
        lines = []
        strengths = final.get("strengths", [])[:2]
        weaknesses = final.get("weaknesses", [])[:2]
        coaching   = final.get("emotion_coaching", [])

        if strengths:
            lines.append("✓ " + "\n✓ ".join(strengths))
        if weaknesses:
            lines.append("\n△ " + "\n△ ".join(weaknesses))
        if coaching:
            lines.append("\n👁 " + "\n👁 ".join(coaching))

        self.coaching_box.config(state="normal")
        self.coaching_box.delete("1.0", tk.END)
        self.coaching_box.insert(tk.END, "\n".join(lines))
        self.coaching_box.config(state="disabled")

    # ── Queue polling ─────────────────────────────────────────────────────────

    EMOTION_EMOJI = {
        "happy":   "😊", "neutral": "😐", "fear":    "😟",
        "angry":   "😠", "sad":     "😢", "surprise":"😮",
        "disgust": "😒", "contempt":"😑",
    }

    def _poll(self):
        try:
            while True:
                msg  = self.q.get_nowait()
                role = msg.get("role", "")
                text = msg.get("text", "")
                tag  = msg.get("tag",  "")

                if tag == "intro" or role == "alex" and tag in ("intro","transition","ack","wrap_up"):
                    self._chat_append("Alex", "alex_lbl", text,
                                      "ack" if tag=="ack" else "alex")

                elif tag == "part_header":
                    self._chat_divider(text)

                elif tag == "question":
                    q_num = msg.get("q_num", "?")
                    total = msg.get("total", "?")
                    part  = msg.get("part",  "?")
                    self.q_lbl.config(text=f"Part {part}  ·  Q {q_num}/{total}")
                    self._chat_append("Alex", "alex_lbl", text, "question")

                elif tag == "listening":
                    self._listening = True
                    self.mic_lbl.config(fg=USER_COL)
                    self.status_lbl.config(text="🎙 Listening...", fg=USER_COL)

                elif tag == "answer" or role == "user":
                    self._listening = False
                    self.mic_lbl.config(fg=MUTED)
                    self.status_lbl.config(text="")
                    self._chat_append("You", "user_lbl", text, "user")

                elif tag == "system":
                    if text != "listening":
                        self.chat.config(state="normal")
                        self.chat.insert(tk.END, f"\n{text}\n", "system")
                        self.chat.config(state="disabled")
                        self.chat.see(tk.END)

                elif tag == "scoring":
                    self.status_lbl.config(text="⏳ Scoring...", fg=MUTED)

                elif tag == "result":
                    self._chat_result(text)
                    final = msg.get("final", {})
                    parts = msg.get("parts", [{}, {}, {}])
                    self._show_scores(final, parts)
                    self._reset_exam_ui()
                    self.status_lbl.config(text="Exam complete ✓", fg=ACCENT)

                # Live emotion updates (emitted by emotion thread if wired up)
                elif tag == "emotion_live":
                    emotion = msg.get("emotion", "neutral")
                    emoji   = self.EMOTION_EMOJI.get(emotion, "😐")
                    self.emotion_lbl.config(text=emoji)
                    self.emotion_text.config(text=emotion.capitalize())

        except queue.Empty:
            pass

        self.root.after(100, self._poll)

    def run(self):
        self.root.mainloop()