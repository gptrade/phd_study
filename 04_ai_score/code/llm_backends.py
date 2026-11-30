"""Language-model backends for generating the AI reference corpus. Both are free.

  mlx     an open-weight model run locally on Apple Silicon (pip install mlx-lm)
  gemini  Google's Gemini API, free tier (GEMINI_API_KEY in .env)

Every backend exposes .name (recorded with each generated text) and
.complete(prompt) -> str.
"""
import time

import requests


class QuotaExhausted(RuntimeError):
    """The free tier's daily limit is used up: stop now, resume later."""


class MLXBackend:
    def __init__(self, model: str, temperature: float = 0.7, max_tokens: int = 700):
        try:
            from mlx_lm import generate, load
        except ImportError as e:
            raise SystemExit("mlx-lm is not installed. In the PyCharm Terminal run:\n"
                             "    python -m pip install mlx-lm") from e
        self._generate = generate
        self.model, self.tokenizer = load(model)
        self.name = f"mlx:{model}"
        self.temperature, self.max_tokens = temperature, max_tokens
        try:  # mlx-lm >= 0.20 takes a sampler; older versions take temp=
            from mlx_lm.sample_utils import make_sampler
            self._kw = {"sampler": make_sampler(temp=temperature)}
        except ImportError:
            self._kw = {"temp": temperature}

    def complete(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        text = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        out = self._generate(self.model, self.tokenizer, prompt=text,
                             max_tokens=self.max_tokens, verbose=False, **self._kw)
        return out.strip()


class GeminiBackend:
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, model: str, api_key: str, temperature: float = 0.7, max_tokens: int = 900,
                 min_interval: float = 6.0):
        if not api_key:
            raise SystemExit("GEMINI_API_KEY is empty. Get a free key at aistudio.google.com "
                             "(Get API key) and add GEMINI_API_KEY=\"...\" to your .env file.")
        self.model, self.api_key = model, api_key
        self.name = f"gemini:{model}"
        self.config = {"temperature": temperature, "maxOutputTokens": max_tokens}
        self.min_interval = min_interval      # seconds between calls: stays under free per-minute limits
        self._last = 0.0

    def complete(self, prompt: str) -> str:
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": self.config}
        for attempt in range(6):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = requests.post(self.URL.format(model=self.model), params={"key": self.api_key},
                                  json=body, timeout=120)
            except requests.RequestException:
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code == 200:
                parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                return "".join(p.get("text", "") for p in parts).strip()
            if r.status_code == 429:
                msg = r.text.lower()
                if "per day" in msg or "perday" in msg or "daily" in msg:
                    raise QuotaExhausted("Gemini free daily limit reached")
                time.sleep(30 * (attempt + 1))
                continue
            if r.status_code >= 500:
                time.sleep(15 * (attempt + 1))
                continue
            raise RuntimeError(f"Gemini error {r.status_code}: {r.text[:300]}")
        raise RuntimeError("Gemini: too many failed attempts")


def make_backend(spec: str, gemini_key: str = ""):
    """'mlx:<huggingface repo>' or 'gemini:<model name>'."""
    kind, _, model = spec.partition(":")
    if kind == "mlx":
        return MLXBackend(model)
    if kind == "gemini":
        return GeminiBackend(model, gemini_key)
    raise SystemExit(f"Unknown backend '{spec}'. Use mlx:<model> or gemini:<model>.")
