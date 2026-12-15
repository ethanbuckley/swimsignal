"""dipcast: sewage-pollution risk forecasts for inland swim spots."""

import os
import tomllib
from pathlib import Path

__version__ = "0.1.0"

# Feature switches from switches.toml at the repository root (under DIPCAST_ROOT when that is set), so turning one on
# needs no line in .github/workflows/site.yml, which a session's token cannot push. Read here, on the first import of
# any dipcast module, because config and other modules read switches at import time. A switch the environment already
# sets to a non-empty value wins: a repository variable that site.yml passes, or "0" there to force one off. site.yml
# passes an unset variable as "", which counts as unset. Tests turn the file off (tests/conftest.py).
SWITCHES_FILE = "switches.toml"
SWITCHES_OFF_ENV = "DIPCAST_SWITCHES"   # "off": read no file


def load_switches(path: Path, environ=os.environ) -> dict[str, str]:
    """Set each switch in path whose value is non-empty and which environ leaves unset or empty; return those set.
    A missing file sets nothing. A key not starting DIPCAST_, or a value that is not a string, raises ValueError, as
    does a file that is not TOML: a build stops rather than run with a switch it misread."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    applied = {}
    for key, value in tomllib.loads(text).items():
        if not key.startswith("DIPCAST_") or not isinstance(value, str):
            raise ValueError(f"{path}: {key} = {value!r}: a switch is a DIPCAST_ name with a quoted value")
        if value.strip() and not environ.get(key, "").strip():
            environ[key] = value.strip()
            applied[key] = value.strip()
    return applied


SWITCHES_FROM_FILE: dict[str, str] = {}
if os.environ.get(SWITCHES_OFF_ENV, "").strip().lower() != "off":
    SWITCHES_FROM_FILE = load_switches(
        Path(os.environ.get("DIPCAST_ROOT", Path(__file__).resolve().parents[2])) / SWITCHES_FILE)
