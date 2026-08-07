"""Voice profile: load the user's configured voice and brief the drafting step.

The actual rewriting into the user's voice is performed by the `voice-style`
Claude skill (an LLM step). This module owns the *configuration* side: it loads
the fillable voice profile and turns it into a brief that must accompany every
draft request, so drafting is never done without the user's voice in context.
"""

from __future__ import annotations

import tomllib
from pathlib import Path


class VoiceProfileError(RuntimeError):
    pass


_REQUIRED_SECTIONS = ("identity", "style")


def load_profile(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise VoiceProfileError(
            f"voice profile not found at {path}. Copy "
            "config/voice-profile.example.toml and fill it in."
        )
    profile = tomllib.loads(path.read_text())
    missing = [s for s in _REQUIRED_SECTIONS if s not in profile]
    if missing:
        raise VoiceProfileError(
            f"voice profile at {path} is missing sections: {', '.join(missing)}"
        )
    return profile


def voice_brief(profile: dict) -> str:
    identity = profile.get("identity", {})
    style = profile.get("style", {})
    lines = [
        "Write in the user's own voice using this profile. Do not add any AI",
        "disclaimer/banner and do not claim a human wrote it.",
        f"- Name: {identity.get('name', '')}",
        f"- Role: {identity.get('role', '')}",
        f"- Tone: {style.get('tone', '')}",
        f"- Formality: {style.get('formality', '')}",
        f"- Greetings: {style.get('greetings', '')}",
        f"- Sign-off: {style.get('sign_off', '')}",
        f"- Sentence length: {style.get('sentence_length', '')}",
        f"- Quirks/dialect: {style.get('quirks', '')}",
        f"- Avoid: {style.get('avoid', '')}",
    ]
    samples = profile.get("samples", {}).get("messages", [])
    if samples:
        lines.append("Reference samples of the user's writing:")
        lines.extend(f"  > {s}" for s in samples)
    return "\n".join(line for line in lines if line.strip())
