"""
QuestionGenerator: Generates IELTS Speaking questions via OpenRouter (free LLM).
Uses OpenAI-compatible API.
"""

import re
import random
from openai import OpenAI
from config import Config


PART1_TOPICS = [
    "hometown","hobbies","food","family","friends","daily routine",
    "weather","sports","music","reading","shopping","cooking",
    "travel","technology","social media","transport","animals",
    "clothes","morning routine","weekends","neighbors","school",
    "work","languages","art","films","celebrations","sleep",
    "walking","nature","gardens","gifts","photos","memories",
]

PART2_TOPICS = [
    "a person who inspired you","a memorable journey","a skill you learned",
    "a book that influenced you","a place you love","a challenging experience",
    "a childhood memory","a teacher who helped you","a piece of technology",
    "a celebration you enjoyed","a sport or game","a piece of art",
    "a time you helped someone","a goal you achieved","a historical place",
    "a gift you received","a festival in your country","a change in your life",
]

PART3_TOPICS = [
    "technology and society","education systems","environmental issues",
    "globalization","healthcare","urbanization","cultural preservation",
    "social media impact","gender equality","economic development",
    "immigration","work-life balance","mental health awareness",
    "role of government","youth and society","media influence",
    "traditional vs modern values","climate change solutions",
]


def _normalize(q: str) -> str:
    q = q.lower().strip()
    q = re.sub(r'^(can you|could you|do you think|describe|talk about|tell me about)\s+', '', q)
    q = re.sub(r'[?.!,]', '', q)
    return q.strip()


class QuestionGenerator:
    def __init__(self, config: Config):
        self.client = OpenAI(
            api_key=config.OPENROUTER_API_KEY,
            base_url="https://openrouter.ai/api/v1",
        )
        self.model  = config.LLM_MODEL
        self._asked = {1: set(), 2: set(), 3: set()}

    def generate_all(self) -> dict:
        return {
            "part1": self._generate_part1(),
            "part2": self._generate_part2(),
            "part3": self._generate_part3(),
        }

    def _generate_part1(self) -> list:
        topics = random.sample(PART1_TOPICS, 5)
        return [self._unique_question(self._part1_prompt(t), part=1) for t in topics]

    def _generate_part2(self) -> str:
        used = {_normalize(t) for t in self._asked[2]}
        pool = [t for t in PART2_TOPICS if _normalize(t) not in used] or PART2_TOPICS
        topic = random.choice(pool)
        return self._unique_question(self._part2_prompt(topic), part=2)

    def _generate_part3(self) -> list:
        topics = random.sample(PART3_TOPICS, 3)
        return [self._unique_question(self._part3_prompt(t), part=3) for t in topics]

    def _part1_prompt(self, topic):
        return (f'Generate ONE IELTS Speaking Part 1 question about: "{topic}".\n'
                f'Return ONLY the question text, nothing else.')

    def _part2_prompt(self, topic):
        return (f'Generate ONE IELTS Speaking Part 2 cue card about: "{topic}".\n'
                f'Start with "Describe..." or "Talk about..."\n'
                f'Include exactly 3 bullet points using dashes (-).\n'
                f'Return ONLY the cue card text, nothing else.')

    def _part3_prompt(self, topic):
        return (f'Generate ONE IELTS Speaking Part 3 discussion question about: "{topic}".\n'
                f'Return ONLY the question text, nothing else.')

    def _unique_question(self, prompt: str, part: int) -> str:
        if len(self._asked[part]) > 150:
            self._asked[part].clear()
        last_q = ""
        for attempt in range(5):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=1.0,
                    max_tokens=150,
                )
                q = resp.choices[0].message.content.strip().strip('"\'')
                last_q = q
                norm = _normalize(q)
                if norm not in self._asked[part]:
                    self._asked[part].add(norm)
                    return q
            except Exception as e:
                print(f"QuestionGenerator attempt {attempt+1} failed: {e}")
        return last_q