"""Einfacher dateibasierter JSON-Cache.

Ein Eintrag pro Ticker als eigene JSON-Datei mit Zeitstempel. Bewusst
kein Redis/SQLite: Bei einem Eintrag pro Ticker ist eine Datei pro Key
trivial zu inspizieren (einfach die JSON-Datei öffnen) und zu löschen,
und es gibt keine zusätzliche Infrastruktur-Abhängigkeit.
"""

import json
import re
import time
from pathlib import Path

import config


class JsonCache:
    def __init__(self, cache_dir: Path | str = config.CACHE_DIR,
                 ttl_seconds: int = config.CACHE_TTL_SECONDS):
        self.cache_dir = Path(cache_dir)
        self.ttl_seconds = ttl_seconds
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        # Key säubern, damit z.B. "BRK.B" oder "^GDAXI" gültige Dateinamen ergeben
        safe = re.sub(r"[^A-Za-z0-9_\-]", "_", key.upper())
        return self.cache_dir / f"{safe}.json"

    def get(self, key: str):
        """Gibt den gecachten Payload zurück oder None (fehlt/abgelaufen/defekt)."""
        path = self._path(key)
        if not path.exists():
            return None
        try:
            with open(path, encoding="utf-8") as fh:
                entry = json.load(fh)
        except (json.JSONDecodeError, OSError):
            return None
        if time.time() - entry.get("cached_at", 0) > self.ttl_seconds:
            return None
        return entry.get("payload")

    def set(self, key: str, payload) -> None:
        entry = {"cached_at": time.time(), "payload": payload}
        with open(self._path(key), "w", encoding="utf-8") as fh:
            json.dump(entry, fh, ensure_ascii=False, indent=2, default=str)

    def clear(self, key: str | None = None) -> None:
        if key is not None:
            self._path(key).unlink(missing_ok=True)
            return
        for file in self.cache_dir.glob("*.json"):
            file.unlink(missing_ok=True)
