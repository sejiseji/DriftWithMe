"""Independent display-language preference; never part of game progress."""

from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

LANGUAGES = ("ja", "en")
LANGUAGE_KEY = "driftwithme.language.v1"


class LanguageStore:
    def __init__(self, path=None, browser_storage=None, enabled=True):
        self.path = (
            Path(path) if path is not None else Path.home() / ".driftwithme" / "language-v1.json"
        )
        self.browser = browser_storage
        self.enabled = enabled
        self.available = True
        self.value = "ja"
        if enabled and browser_storage is None and sys.platform == "emscripten":
            try:
                from js import localStorage

                self.browser = localStorage
            except Exception:
                self.available = False

    def load(self, default="ja"):
        self.value = default if default in LANGUAGES else "ja"
        if not self.enabled or not self.available:
            return self.value
        try:
            if self.browser is not None:
                raw = self.browser.getItem(LANGUAGE_KEY)
            elif self.path.is_file() and self.path.stat().st_size <= 128:
                raw = self.path.read_text(encoding="utf-8")
            else:
                raw = None
            if isinstance(raw, str) and len(raw) <= 128:
                value = json.loads(raw)
                if isinstance(value, dict) and value.get("language") in LANGUAGES:
                    self.value = value["language"]
        except (OSError, ValueError, TypeError):
            pass
        except Exception:
            self.available = False
        return self.value

    def choose(self, language):
        if language not in LANGUAGES:
            return False
        self.value = language
        if not self.enabled:
            return True
        if not self.available:
            return False
        raw = json.dumps({"language": language}, separators=(",", ":"))
        if self.browser is not None:
            try:
                self.browser.setItem(LANGUAGE_KEY, raw)
            except Exception:
                return False
            return True
        staged = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as stream:
                staged = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(staged, self.path)
            return True
        except OSError:
            return False
        finally:
            if staged is not None and staged.exists():
                with contextlib.suppress(OSError):
                    staged.unlink()
