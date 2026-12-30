"""Guardar únicamente ajustes explícitos del usuario."""
import json
import os
from pathlib import Path
import tempfile


def config_path():
    root = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    return root / "hi-storage-monitor/preferences.json"


def valid(item):
    return (isinstance(item, dict) and isinstance(item.get("alias"), str)
            and len(item["alias"]) <= 64 and type(item.get("hidden")) is bool
            and type(item.get("order")) is int and 0 <= item["order"] <= 9999
            and set(item) == {"alias", "hidden", "order"})


class Settings:
    def __init__(self, path=None):
        self.path = path or config_path()
        try:
            self.data = json.loads(self.path.read_text())
        except FileNotFoundError:
            self.data = {}
        if not isinstance(self.data, dict) or not all(map(valid, self.data.values())):
            raise ValueError("Preferencias inválidas")

    def save(self, key, item):
        if not valid(item):
            raise ValueError("Preferencias inválidas")
        if self.data.get(key) == item:
            return
        data = {**self.data, key: item}
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False) as tmp:
            try:
                json.dump(data, tmp)
                tmp.close()
                os.replace(tmp.name, self.path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        self.data = data
