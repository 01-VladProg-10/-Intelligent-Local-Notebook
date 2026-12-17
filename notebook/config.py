"""Wczytywanie konfiguracji aplikacji z pliku config.json."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    db_path: str = "notes.db"
    ollama_host: str = "http://localhost:11434"
    model: str = "llama3.2:3b"
    timeout_seconds: float = 30


def load_config(path: str = "config.json") -> Config:
    """Zwraca konfiguracje z pliku.

    Gdy pliku nie ma albo jest uszkodzony, uzywane sa wartosci domyslne,
    dzieki temu notatnik zawsze sie uruchomi.
    """
    config_file = Path(path)
    if not config_file.exists():
        return Config()

    try:
        data = json.loads(config_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return Config()

    if not isinstance(data, dict):
        return Config()

    defaults = Config()
    try:
        timeout = float(data.get("timeout_seconds", defaults.timeout_seconds))
    except (TypeError, ValueError):
        timeout = defaults.timeout_seconds
    if timeout <= 0:
        timeout = defaults.timeout_seconds

    return Config(
        db_path=str(data.get("db_path", defaults.db_path)),
        ollama_host=str(data.get("ollama_host", defaults.ollama_host)),
        model=str(data.get("model", defaults.model)),
        timeout_seconds=timeout,
    )
