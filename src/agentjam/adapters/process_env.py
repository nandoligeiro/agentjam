"""Minimal child process environment. This is not operating-system isolation."""
import os
from collections.abc import Mapping

# Keep basic runtime lookup, locale, home-based CLI configuration and Windows startup.
# Do not forward arbitrary environment variables, even if they lack a secret-like name.
BASE_KEYS = frozenset({
    "PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR",
    "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE",
    "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
    "XDG_DATA_HOME", "XDG_STATE_HOME", "SYSTEMDRIVE",
})

def minimal_process_environment(source: Mapping[str, str] | None = None) -> dict[str, str]:
    values = os.environ if source is None else source
    return {key: value for key, value in values.items() if key.upper() in BASE_KEYS}
