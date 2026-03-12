"""
Evaluator: Scores IELTS answers via OpenRouter (free LLM) + emotion data.
"""

import json
from openai import OpenAI
from config import Config

WEIGHTS = [0.25, 0.40, 0.35]


def _delivery_label(score: float) -> str:
    if score >= 85: return "Excellent Delivery"
    if score >= 70: return "Good Delivery"
    if score >= 55: return "Satisfactory Delivery"
    if score >= 40: return "Needs Improvement"
    return "Poor Delivery"


class Evaluator:
    def __init__(self, config: Config):
        self.client = OpenAI(
            api_key=config.OPENROUTER_API_KEY,
            base_url="https://openrouter.ai/api/v1",
        )
        self.model = config.LLM_MODEL

    def evaluate_part(self, part: int, questions: list, answers: list,
                      emotion_data: dict = None) -> dict:
        qa_text = "\n".join(f"Q: {q}\nA: {a}" for q, a in zip(questions, answers))
        prompt = f"""You are an expert IELTS examiner. Evaluate this Part {part} speaking response.

{qa_text}

Score each criterion from 0-9 (use 0.5 increments):
- fluency: Fluency and Coherence
- vocabulary: Lexical Resource
- grammar: Grammatical Range and Accuracy
- pronunciation: Pronunciation (infer from writing style)

Also provide:
- overall: average of the 4 scores rounded to nearest 0.5
- feedback: 2-3 sentence coaching note
- strengths: one key strength
- weaknesses: one key area to improve

Return ONLY valid JSON, no markdown, no extra text:
{{"fluency":6.5,"vocabulary":6.0,"grammar":6.5,"pronunciation":6.0,"overall":6.5,"feedback":"...","strengths":"...","weaknesses":"..."}}"""

        for attempt in range(3):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=300,
                )
                text = resp.choices[0].message.content.strip()
                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:]
                scores = json.loads(text.strip())
                if emotion_data:
                    scores = self._apply_emotion(scores, emotion_data)
                scores["delivery_score"] = emotion_data.get("delivery_score", 50) if emotion_data else 50
                scores["delivery_label"] = _delivery_label(scores["delivery_score"])
                return scores
            except Exception as e:
                print(f"Evaluator attempt {attempt+1} failed: {e}")

        return {
            "fluency": 5.0, "vocabulary": 5.0, "grammar": 5.0,
            "pronunciation": 5.0, "overall": 5.0,
            "feedback": "Could not evaluate this part.",
            "strengths": "—", "weaknesses": "—",
            "delivery_score": 50, "delivery_label": "Satisfactory Delivery"
        }

    def _apply_emotion(self, scores: dict, emotion: dict) -> dict:
        nervous_pct  = emotion.get("nervous_percentage", 0)
        positive_pct = emotion.get("positive_percentage", 0)
        eye_contact  = emotion.get("eye_contact_percentage", 50)
        fluency = scores.get("fluency", 5.0)
        if nervous_pct > 70:   fluency = max(0, fluency - 1.0)
        elif nervous_pct > 50: fluency = max(0, fluency - 0.5)
        elif nervous_pct > 30: fluency = max(0, fluency - 0.25)
        if positive_pct > 60:  fluency = min(9, fluency + 0.5)
        if eye_contact < 25:   fluency = max(0, fluency - 0.25)
        scores["fluency"] = round(fluency * 2) / 2
        scores["overall"] = round(
            (scores["fluency"] + scores["vocabulary"] +
             scores["grammar"] + scores["pronunciation"]) / 4 * 2
        ) / 2
        return scores

    def aggregate(self, part_scores: list) -> dict:
        keys = ["fluency", "vocabulary", "grammar", "pronunciation", "overall"]
        result = {k: round(sum(WEIGHTS[i] * part_scores[i].get(k, 5.0)
                               for i in range(len(part_scores))) * 2) / 2
                  for k in keys}
        result["feedback"] = " ".join(p.get("feedback", "") for p in part_scores)
        result["delivery_score"] = sum(WEIGHTS[i] * part_scores[i].get("delivery_score", 50)
                                       for i in range(len(part_scores)))
        result["delivery_label"] = _delivery_label(result["delivery_score"])
        return result