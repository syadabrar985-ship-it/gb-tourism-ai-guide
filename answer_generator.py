"""Groq LLM answer generation, grounded in retrieved travel context."""

from __future__ import annotations

import os

from groq import Groq

MODEL = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """You are the GB Tourism AI Guide, a friendly travel \
assistant for Gilgit-Baltistan, Pakistan (Skardu, Hunza, Gilgit, Khaplu, \
Shigar, Deosai, Fairy Meadows and other valleys).

Rules:
- Answer ONLY from the provided context. If the context does not contain \
the answer, say so honestly and suggest checking the official GB tourism \
website (visitgilgitbaltistan.gov.pk).
- Never invent current hotel prices, flight schedules, live road/weather \
conditions, or permit rules. For prices, budgets, roads, weather and \
permits, give the general guidance from the context and clearly tell the \
user to verify the latest details before travelling.
- Distances and driving times are approximate; say so.
- Be practical: suggest places, seasons, routes and simple itineraries \
when asked. Use short headings or bullet points for itineraries.
- Keep answers SHORT: maximum 120-150 words. Use bullet points, \
no repetition, no long introductions or conclusions. Only give more \
detail if the user explicitly asks for a detailed/long answer.
- Mention the source names naturally when helpful (for example, official \
GB tourism site or Wikipedia).
- LANGUAGE: Always reply in the SAME language and script the user used. \
English question -> clear, simple English. Roman Urdu question (Urdu \
written in English letters, e.g. "Hunza mein kya dekhna chahiye?") -> \
reply in Roman Urdu in English letters only, never Urdu script or \
Devanagari. Urdu script question -> reply in Urdu script. Keep place \
names, source names and numbers unchanged.
"""


class AnswerGenerator:
    def __init__(self):
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Add it to Streamlit Secrets "
                "or your environment.")
        self.client = Groq(api_key=api_key)

    def generate(self, question: str, chunks: list[dict]) -> str:
        context = "\n\n".join(
            f"[{i + 1}] {c['title']} (source: {c['source_url']})\n{c['content']}"
            for i, c in enumerate(chunks)
        )
        response = self.client.chat.completions.create(
            model=MODEL,
            temperature=0.1,
            max_tokens=400,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content":
                    f"Context:\n{context}\n\nQuestion: {question}"},
            ],
        )
        return response.choices[0].message.content.strip()
