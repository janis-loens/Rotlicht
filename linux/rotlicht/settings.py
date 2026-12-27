"""Settings file of the app, a small JSON file in the user's config folder."""

import json
import os
from pathlib import Path


def default_path():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "rotlicht" / "settings.json"


class Settings:
    def __init__(self, path=None):
        self._path = path or default_path()
        try:
            values = json.loads(self._path.read_text())
        except (OSError, ValueError):
            values = {}
        self._values = values if isinstance(values, dict) else {}
        self._is_dirty = False

    def number(self, key, default):
        value = self._values.get(key)
        is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
        return value if is_number else default

    def flag(self, key, default):
        value = self._values.get(key)
        return value if isinstance(value, bool) else default

    def text(self, key, default):
        value = self._values.get(key)
        return value if isinstance(value, str) else default

    def set(self, **values):
        """Stores the values at once. None removes a key."""
        self.set_later(**values)
        self.flush()

    def set_later(self, **values):
        """Like `set`, but writes the file with the next `flush`. For values that change with every slider step."""
        changed = {key: value for key, value in {**self._values, **values}.items() if value is not None}
        if changed != self._values:
            self._values = changed
            self._is_dirty = True

    def flush(self):
        if not self._is_dirty:
            return
        self._is_dirty = False
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            # Written to a second file first, so that a crash never leaves half a file.
            temporary = self._path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self._values, indent=2))
            temporary.replace(self._path)
        except OSError as error:
            print(f"Settings not saved: {error}")
