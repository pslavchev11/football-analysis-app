"""Provider keys and flags. Read from the process environment first, then the repo's ``.env``.

Keys stay server-side: nothing here is ever returned by the API or written to a log.
"""

import os

from .. import config


def _env_file() -> dict[str, str]:
    try:
        text = config.ENV_FILE.read_text(encoding="utf-8")
    except OSError:
        return {}
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def get(name: str) -> str:
    """The setting's value, or an empty string when it is not set."""
    return (os.environ.get(name) or _env_file().get(name) or "").strip()


def flag(name: str) -> bool:
    return get(name).lower() in ("1", "true", "yes", "on")
