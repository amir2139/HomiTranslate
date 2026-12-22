"""Translation style profiles. A profile only appends instructions to the system prompt.

Keeping profiles as data (instead of code) makes them testable, localizable and cache-safe:
the profile id is part of the cache scope, so changing the style never reuses old strings.
"""

PROFILES = [
    {
        "id": "natural",
        "name_en": "Natural",
        "name_fa": "طبیعی و روان",
        "description_fa": "لحن روزمره و خوانا؛ مناسب دیالوگ‌ها و متن‌های عمومی بازی.",
        "description_en": "Everyday, fluent tone for dialogue and general game text.",
        "prompt": ("Write natural, idiomatic game localization in the target language. Prefer how a "
                   "native player would say it over a literal word-for-word rendering."),
    },
    {
        "id": "formal",
        "name_en": "Formal",
        "name_fa": "رسمی",
        "description_fa": "متن مؤدبانه و رسمی؛ مناسب منوها، پیام‌های سیستمی و دیالوگ شخصیت‌های رسمی.",
        "description_en": "Polite and formal wording for menus, system messages and officials.",
        "prompt": ("Use a formal, polite register appropriate for system messages, menus and official "
                   "characters. Avoid slang and contractions where the target language allows it."),
    },
    {
        "id": "concise",
        "name_en": "Concise (UI)",
        "name_fa": "مختصر (رابط کاربری)",
        "description_fa": "کوتاه‌ترین ترجمه‌ی ممکن برای دکمه‌ها و برچسب‌های تنگ.",
        "description_en": "As short as possible for buttons, labels and tight HUD space.",
        "prompt": ("The text is for UI buttons, labels or HUD elements. Keep translations as short as "
                   "possible while preserving meaning; never pad with extra words."),
    },
    {
        "id": "cinematic",
        "name_en": "Cinematic / Literary",
        "name_fa": "سینمایی و ادبی",
        "description_fa": "روایت حماسی و ادبی؛ مناسب داستان، میان‌پرده‌ها و شخصیت‌های نمایشی.",
        "description_en": "Epic, literary narration for story scenes and dramatic characters.",
        "prompt": ("Use vivid, literary and cinematic language suited to a story-driven game. It is fine "
                   "to be slightly more expressive than the source while staying faithful to its meaning."),
    },
    {
        "id": "friendly",
        "name_en": "Friendly / Casual",
        "name_fa": "دوستانه و خودمانی",
        "description_fa": "لحن گرم و صمیمی؛ مناسب بازی‌های کژوال و کاراکترهای طنز.",
        "description_en": "Warm, casual tone for casual games and comedic characters.",
        "prompt": ("Use a warm, casual and friendly tone. Colloquial expressions are welcome when they "
                   "fit the character and the game's style."),
    },
]

_BY_ID = {p["id"]: p for p in PROFILES}
DEFAULT_PROFILE = "natural"


def get_profile(profile_id=None):
    """Return a profile dict (a copy). Unknown ids fall back to the default."""
    p = _BY_ID.get(str(profile_id or "").strip().lower()) or _BY_ID[DEFAULT_PROFILE]
    return dict(p)


def resolve(profile_id=None):
    """Shape expected by engine.system_prompt: {id, name, prompt}."""
    p = get_profile(profile_id)
    return {"id": p["id"], "name": p["name_en"], "prompt": p["prompt"]}


def list_profiles():
    return [dict(p) for p in PROFILES]


def prompt_for(profile_id=None):
    return get_profile(profile_id)["prompt"]
