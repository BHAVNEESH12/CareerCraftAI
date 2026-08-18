"""
api_manager.py
================
Unified AI gateway for CareerCraft AI.

Why this exists:
Judges/demos can hit free-tier rate limits mid-session. Instead of the app
crashing, this module silently rotates across FOUR API keys (2x Gemini,
2x Groq) so the user never sees an error as long as at least one key/provider
is alive.

Fallback order (text tasks):
    Gemini Key 1 -> Gemini Key 2 -> Groq Key 1 -> Groq Key 2

Fallback order (vision tasks - resume photo, ID card style inputs etc.):
    Gemini Key 1 -> Gemini Key 2   (Groq vision models are flaky on free tier,
                                     so vision stays Gemini-only by design)

Fallback order (speech-to-text - interview answers):
    Groq Key 1 (Whisper large-v3) -> Groq Key 2

All functions return plain strings. Callers should NOT need to know which
provider actually answered.
"""

import os
import time
import logging
import streamlit as st

try:
    from dotenv import load_dotenv
    load_dotenv()  # loads .env if present (local dev) — no-op on Streamlit Cloud
except ImportError:
    pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("careercraft.api_manager")

# ---------------------------------------------------------------------------
# Key loading — supports both st.secrets (Streamlit Cloud) and .env (local)
# ---------------------------------------------------------------------------


def _get_key(name: str) -> str:
    """Fetch a key from st.secrets first, then environment variables."""
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name, "")


GEMINI_KEYS = [k for k in [_get_key("GEMINI_API_KEY_1"), _get_key("GEMINI_API_KEY_2")] if k]
GROQ_KEYS = [k for k in [_get_key("GROQ_API_KEY_1"), _get_key("GROQ_API_KEY_2")] if k]

GEMINI_TEXT_MODEL = _get_key("GEMINI_TEXT_MODEL") or "gemini-2.5-flash"
GEMINI_VISION_MODEL = _get_key("GEMINI_VISION_MODEL") or "gemini-2.5-flash"
GROQ_TEXT_MODEL = _get_key("GROQ_TEXT_MODEL") or "llama-3.3-70b-versatile"
GROQ_WHISPER_MODEL = _get_key("GROQ_WHISPER_MODEL") or "whisper-large-v3"


class AllProvidersFailedError(Exception):
    """Raised only when every single key on every provider has failed."""
    pass


# ---------------------------------------------------------------------------
# Low level provider callers
# ---------------------------------------------------------------------------


def _call_gemini_text(api_key: str, system_prompt: str, user_prompt: str, temperature: float = 0.7, max_tokens: int = 4096) -> str:
    import google.generativeai as genai

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name=GEMINI_TEXT_MODEL,
        system_instruction=system_prompt,
    )
    resp = model.generate_content(
        user_prompt,
        generation_config={"temperature": temperature, "max_output_tokens": max_tokens},
    )
    return resp.text


def _call_gemini_vision(api_key: str, system_prompt: str, user_prompt: str, image_bytes: bytes, mime_type: str = "image/jpeg", max_tokens: int = 3072) -> str:
    import google.generativeai as genai

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name=GEMINI_VISION_MODEL,
        system_instruction=system_prompt,
    )
    resp = model.generate_content(
        [
            {"mime_type": mime_type, "data": image_bytes},
            user_prompt,
        ],
        generation_config={"temperature": 0.4, "max_output_tokens": max_tokens},
    )
    return resp.text


def _call_groq_text(api_key: str, system_prompt: str, user_prompt: str, temperature: float = 0.7, max_tokens: int = 4096) -> str:
    from groq import Groq

    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=GROQ_TEXT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return completion.choices[0].message.content


def _call_groq_whisper(api_key: str, audio_bytes: bytes, filename: str = "answer.wav", language: str = None) -> str:
    from groq import Groq

    client = Groq(api_key=api_key)
    kwargs = {
        "file": (filename, audio_bytes),
        "model": GROQ_WHISPER_MODEL,
        "response_format": "text",
    }
    if language:
        kwargs["language"] = language
    transcription = client.audio.transcriptions.create(**kwargs)
    # response_format="text" returns a plain string in newer SDKs, but guard anyway
    return transcription if isinstance(transcription, str) else getattr(transcription, "text", str(transcription))


# ---------------------------------------------------------------------------
# Public unified functions (these are what the rest of the app calls)
# ---------------------------------------------------------------------------


def generate_text(system_prompt: str, user_prompt: str, temperature: float = 0.7, prefer: str = "gemini", max_tokens: int = 4096) -> str:
    """
    Generate text with full 4-key fallback.
    prefer: 'gemini' or 'groq' — which provider family to try first.
    max_tokens: raise this for schemas that can legitimately run long (e.g. a
    multi-phase roadmap) — the old fixed 2048 cap was silently truncating
    those responses mid-JSON, which is why some phases/topics/resources
    would just disappear from the rendered roadmap.
    """
    errors = []

    def try_gemini():
        for i, key in enumerate(GEMINI_KEYS):
            try:
                return _call_gemini_text(key, system_prompt, user_prompt, temperature, max_tokens)
            except Exception as e:
                errors.append(f"Gemini key {i+1}: {e}")
                logger.warning(f"Gemini key {i+1} failed: {e}")
                time.sleep(0.4)
        return None

    def try_groq():
        for i, key in enumerate(GROQ_KEYS):
            try:
                return _call_groq_text(key, system_prompt, user_prompt, temperature, max_tokens)
            except Exception as e:
                errors.append(f"Groq key {i+1}: {e}")
                logger.warning(f"Groq key {i+1} failed: {e}")
                time.sleep(0.4)
        return None

    order = [try_gemini, try_groq] if prefer == "gemini" else [try_groq, try_gemini]

    for attempt in order:
        result = attempt()
        if result:
            return result

    raise AllProvidersFailedError(
        "All 4 API keys failed. Details:\n" + "\n".join(errors)
    )


def generate_vision(system_prompt: str, user_prompt: str, image_bytes: bytes, mime_type: str = "image/jpeg", max_tokens: int = 3072) -> str:
    """Vision tasks — Gemini only (2-key fallback)."""
    errors = []
    for i, key in enumerate(GEMINI_KEYS):
        try:
            return _call_gemini_vision(key, system_prompt, user_prompt, image_bytes, mime_type, max_tokens)
        except Exception as e:
            errors.append(f"Gemini key {i+1}: {e}")
            logger.warning(f"Gemini vision key {i+1} failed: {e}")
            time.sleep(0.4)

    raise AllProvidersFailedError(
        "Both Gemini keys failed for this vision task. Details:\n" + "\n".join(errors)
    )


def transcribe_audio(audio_bytes: bytes, filename: str = "answer.wav", language: str = None) -> str:
    """Speech-to-text — Groq Whisper only (2-key fallback)."""
    errors = []
    for i, key in enumerate(GROQ_KEYS):
        try:
            return _call_groq_whisper(key, audio_bytes, filename, language)
        except Exception as e:
            errors.append(f"Groq key {i+1}: {e}")
            logger.warning(f"Groq whisper key {i+1} failed: {e}")
            time.sleep(0.4)

    raise AllProvidersFailedError(
        "Both Groq keys failed for transcription. Details:\n" + "\n".join(errors)
    )


def keys_status() -> dict:
    """Used by the sidebar to show a live 'system health' indicator."""
    return {
        "gemini_keys_loaded": len(GEMINI_KEYS),
        "groq_keys_loaded": len(GROQ_KEYS),
        "total_keys_loaded": len(GEMINI_KEYS) + len(GROQ_KEYS),
    }
