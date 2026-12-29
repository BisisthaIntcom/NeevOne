"""Connects to an AI model. Same idea as the SAP app's client, with a model on your own computer added."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def settings():
    """(label, base_url, key, model, runs on this computer?) or None when nothing is set up."""
    p = os.getenv("AI_PROVIDER", "").lower().strip()
    if p == "ollama":
        return ("Ollama on this computer", os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"), "ollama",
                os.getenv("OLLAMA_MODEL", "llama3.1"), True)
    if p in ("", "grok") and os.getenv("GROK_API_KEY") and os.getenv("GROK_BASE_URL"):
        return ("Grok on Azure", os.environ["GROK_BASE_URL"], os.environ["GROK_API_KEY"], os.getenv("GROK_DEPLOYMENT", "grok-4.7"), False)
    if p in ("", "openai") and os.getenv("OPENAI_API_KEY"):
        return ("OpenAI", None, os.environ["OPENAI_API_KEY"], os.getenv("OPENAI_MODEL", "gpt-4o"), False)
    return None


def ask(system: str, messages: list) -> str:
    from openai import OpenAI
    s = settings()
    if not s:
        raise RuntimeError("No AI model is set up")
    _, url, key, model, _ = s
    r = OpenAI(api_key=key, base_url=url, timeout=180, max_retries=1).chat.completions.create(
        model=model, temperature=0.1, messages=[{"role": "system", "content": system}] + messages)
    text = (r.choices[0].message.content or "").strip()
    if not text:
        raise RuntimeError("The AI model sent back an empty answer")
    return text
