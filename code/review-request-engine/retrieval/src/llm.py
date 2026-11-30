"""Gemini free-tier client (REST) plus an offline mock.

Production uses Claude inside Apps Script. The evaluation uses Gemini's free
tier so it costs nothing to run; the prompt is identical either way.
"""
from __future__ import annotations

import os
import time

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


class LLMError(RuntimeError):
    pass


class GeminiClient:
    def __init__(self, model: str | None = None, min_interval: float = 6.0, max_retries: int = 6):
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
        self.min_interval = min_interval
        self.max_retries = max_retries
        self._last = 0.0

    def generate(self, system: str, user: str, temperature: float = 0.0) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature},
        }
        url = f"{GEMINI_BASE}/models/{self.model}:generateContent"
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        delay = 10.0
        for attempt in range(self.max_retries):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            print(f"  calling {self.model}...", flush=True)
            try:
                r = requests.post(url, headers=headers, json=body, timeout=120)
            except requests.exceptions.RequestException as e:
                self._last = time.time()
                print(f"  network problem ({type(e).__name__}); waiting {delay:.0f}s and retrying", flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 120)
                continue
            self._last = time.time()
            if r.status_code in (429, 500, 503):
                print(f"  busy or rate limited (HTTP {r.status_code}); waiting {delay:.0f}s", flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 120)
                continue
            if r.status_code != 200:
                raise LLMError(f"Gemini returned {r.status_code}: {r.text[:300]}")
            data = r.json()
            try:
                return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
            except (KeyError, IndexError) as e:
                raise LLMError(f"Unexpected response: {str(data)[:300]}") from e
        raise LLMError(f"Gave up after {self.max_retries} retries.")


class MockClient:
    """Offline stand-in so tests run with no key. Says nothing about real quality."""

    model = "mock"

    def generate(self, system: str, user: str, temperature: float = 0.0) -> str:
        if "Which response is better" in user:
            return "A"
        grounded = "EXAMPLES OF OUR PAST RESPONSES" in system
        service = system.split("Service: ")[1].split(" |")[0]
        city = system.split("City: ")[1].split("\n")[0]
        close = "See you around the neighborhood!" if grounded else "Thanks for supporting local business!"
        return f"Thank you for your review of our {service} in {city}. We appreciate your trust. {close}"
