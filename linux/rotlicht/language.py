"""Language of the app: English and German."""

import os

# Always in the language itself, so that it can be found in every language.
LANGUAGES = {"de": "Deutsch", "en": "English"}

_current = "en"


def system_language():
    """German for a German system, otherwise English."""
    messages = next((os.environ[key] for key in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(key)), "")
    # As in gettext, LANGUAGE comes first, but has no effect in the C locale.
    if messages.split(".")[0] not in ("", "C", "POSIX"):
        messages = os.environ.get("LANGUAGE") or messages
    return "de" if messages.lower().startswith("de") else "en"


def set_language(choice):
    """Takes "de" or "en". Everything else follows the system."""
    global _current
    _current = choice if choice in LANGUAGES else system_language()


def tr(english, german):
    """Text in the current language."""
    return german if _current == "de" else english
