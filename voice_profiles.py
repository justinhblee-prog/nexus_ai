"""Dependency-free voice profile selection shared by local and hosted renderers."""

CHANNEL_VOICE_PROFILES = {
    "Future Leak": ("ko-KR-InJoonNeural", "+12%", "+2Hz"),
    "Money Glitch": ("ko-KR-InJoonNeural", "+12%", "+0Hz"),
    "Secret Vault 24": ("ko-KR-InJoonNeural", "+10%", "-2Hz"),
    "Dark Files Global": ("ko-KR-HyunsuMultilingualNeural", "+8%", "-4Hz"),
    "Unseen Truth": ("ko-KR-HyunsuMultilingualNeural", "+10%", "-2Hz"),
    "Brain Glitch": ("ko-KR-SunHiNeural", "+14%", "+3Hz"),
    "Silent Signals": ("ko-KR-SunHiNeural", "+13%", "+2Hz"),
    "30Sec Shift": ("ko-KR-SunHiNeural", "+14%", "+2Hz"),
    "99% Missed": ("ko-KR-SunHiNeural", "+15%", "+3Hz"),
    "Why Nobody Tells": ("ko-KR-SunHiNeural", "+14%", "+2Hz"),
}
DEFAULT_VOICE_PROFILE = ("ko-KR-SunHiNeural", "+13%", "+2Hz")
SUPPORTED_EDGE_VOICES = frozenset(
    {
        "ko-KR-SunHiNeural",
        "ko-KR-InJoonNeural",
        "ko-KR-HyunsuMultilingualNeural",
        "en-US-JennyNeural",
        "en-US-GuyNeural",
        "ja-JP-NanamiNeural",
        "ja-JP-KeitaNeural",
    }
)
LOCALE_DEFAULTS = {
    "ko": ("ko-KR-SunHiNeural", "ko-KR"),
    "en": ("en-US-JennyNeural", "en-US"),
    "ja": ("ja-JP-NanamiNeural", "ja-JP"),
}


def resolve_voice_settings(channel_name, settings=None):
    voice, rate, pitch = CHANNEL_VOICE_PROFILES.get(channel_name, DEFAULT_VOICE_PROFILE)
    settings = settings if isinstance(settings, dict) else {}
    selected = settings.get("voice_profile")
    if selected in SUPPORTED_EDGE_VOICES:
        voice = selected
    selected_rate = settings.get("voice_rate", 12)
    selected_pitch = settings.get("voice_pitch", 2)
    if isinstance(selected_rate, int) and not isinstance(selected_rate, bool) and -20 <= selected_rate <= 30:
        rate = f"{selected_rate:+d}%"
    if isinstance(selected_pitch, int) and not isinstance(selected_pitch, bool) and -10 <= selected_pitch <= 10:
        pitch = f"{selected_pitch:+d}Hz"
    fallback_language = {"en": "en", "ja": "ja"}.get(voice.split("-")[0].lower(), "ko")
    return voice, rate, pitch, fallback_language


def voice_settings_for_locale(settings, locale):
    result = dict(settings) if isinstance(settings, dict) else {}
    language = str(locale or "").split("-")[0].lower()
    defaults = LOCALE_DEFAULTS.get(language)
    if defaults:
        voice, caption_language = defaults
        current = str(result.get("voice_profile") or "")
        if not current.lower().startswith(language + "-"):
            result["voice_profile"] = voice
        result["caption_language"] = caption_language
    return result
