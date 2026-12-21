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

# Single source of truth for selectable Edge TTS voices.
# (voice id, gender, languages it can speak natively)
# Microsoft "Multilingual" neural voices read Korean/Japanese/English text in that
# language, which gives Korean scripts more than one male and one female timbre.
_MULTI = ("ko", "en", "ja")
VOICE_CATALOG = (
    ("ko-KR-SunHiNeural", "female", ("ko",)),
    ("ko-KR-InJoonNeural", "male", ("ko",)),
    ("ko-KR-HyunsuMultilingualNeural", "male", _MULTI),
    ("en-US-AvaMultilingualNeural", "female", _MULTI),
    ("en-US-EmmaMultilingualNeural", "female", _MULTI),
    ("de-DE-SeraphinaMultilingualNeural", "female", _MULTI),
    ("fr-FR-VivienneMultilingualNeural", "female", _MULTI),
    ("en-US-AndrewMultilingualNeural", "male", _MULTI),
    ("en-US-BrianMultilingualNeural", "male", _MULTI),
    ("de-DE-FlorianMultilingualNeural", "male", _MULTI),
    ("fr-FR-RemyMultilingualNeural", "male", _MULTI),
    ("en-US-JennyNeural", "female", ("en",)),
    ("en-US-AriaNeural", "female", ("en",)),
    ("en-US-MichelleNeural", "female", ("en",)),
    ("en-US-GuyNeural", "male", ("en",)),
    ("en-US-ChristopherNeural", "male", ("en",)),
    ("en-US-EricNeural", "male", ("en",)),
    ("ja-JP-NanamiNeural", "female", ("ja",)),
    ("ja-JP-KeitaNeural", "male", ("ja",)),
)
VOICE_GENDER = {voice: gender for voice, gender, _ in VOICE_CATALOG}
VOICE_LANGUAGES = {voice: languages for voice, _, languages in VOICE_CATALOG}
SUPPORTED_EDGE_VOICES = frozenset(VOICE_GENDER)
LOCALE_DEFAULTS = {
    "ko": ("ko-KR-SunHiNeural", "ko-KR"),
    "en": ("en-US-JennyNeural", "en-US"),
    "ja": ("ja-JP-NanamiNeural", "ja-JP"),
}
# Same-gender replacement when a platform locale needs a different language.
LOCALE_GENDER_DEFAULTS = {
    ("ko", "female"): "ko-KR-SunHiNeural",
    ("ko", "male"): "ko-KR-InJoonNeural",
    ("en", "female"): "en-US-JennyNeural",
    ("en", "male"): "en-US-GuyNeural",
    ("ja", "female"): "ja-JP-NanamiNeural",
    ("ja", "male"): "ja-JP-KeitaNeural",
}


def voice_supports_language(voice, language):
    return str(language or "").split("-")[0].lower() in VOICE_LANGUAGES.get(voice, ())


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
    languages = VOICE_LANGUAGES.get(voice, ("ko",))
    if len(languages) == 1:
        fallback_language = languages[0]
    else:
        caption = str(settings.get("caption_language") or "ko-KR").split("-")[0].lower()
        fallback_language = caption if caption in languages else "ko"
    return voice, rate, pitch, fallback_language


def voice_settings_for_locale(settings, locale):
    result = dict(settings) if isinstance(settings, dict) else {}
    language = str(locale or "").split("-")[0].lower()
    defaults = LOCALE_DEFAULTS.get(language)
    if defaults:
        voice, caption_language = defaults
        current = str(result.get("voice_profile") or "")
        if not voice_supports_language(current, language):
            gender = VOICE_GENDER.get(current)
            result["voice_profile"] = LOCALE_GENDER_DEFAULTS.get((language, gender), voice)
        result["caption_language"] = caption_language
    return result
