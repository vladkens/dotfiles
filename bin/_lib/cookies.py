import json
import plistlib
import re
import shutil
import subprocess
from pathlib import Path

# Bundle ids of the browsers unjar reads, by unjar's names.
BROWSERS = {
    "com.google.chrome": "chrome",
    "org.chromium.chromium": "chromium",
    "com.microsoft.edgemac": "edge",
    "com.brave.browser": "brave",
    "com.vivaldi.vivaldi": "vivaldi",
    "com.operasoftware.opera": "opera",
    "company.thebrowser.browser": "arc",
    "net.imput.helium": "helium",
    "org.mozilla.firefox": "firefox",
    "com.apple.safari": "safari",
}
HANDLERS = "~/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure.plist"


def default_browser() -> str | None:
    """unjar's name of the macOS default browser, the https handler."""
    try:
        handlers = plistlib.loads(Path(HANDLERS).expanduser().read_bytes())["LSHandlers"]
    except (OSError, KeyError, plistlib.InvalidFileException):
        return None

    for x in handlers:
        if x.get("LSHandlerURLScheme") == "https":
            return BROWSERS.get(x.get("LSHandlerRoleAll", "").lower())
    return None


def browser_cookies(domain: str, login: str, out: Path) -> Path | None:
    """`domain`'s cookies.txt in `out` from the first browser profile with the `login` cookie: the
    default browser's default profile first, then the other default profiles, then the rest.
    None without unjar (https://github.com/vladkens/unjar) or such a profile."""
    if not shutil.which("unjar"):
        return None

    rows = subprocess.run(
        ["unjar", "list"], capture_output=True, text=True, check=False
    ).stdout.splitlines()
    rows = [re.split(r"\s{2,}", x.strip()) for x in rows[1:] if x.strip()]
    # browser, profile, [yes,] path
    main = default_browser()
    default = [len(r) == 4 and r[2] == "yes" for r in rows]
    order = sorted(
        range(len(rows)), key=lambda i: (not (default[i] and rows[i][0] == main), not default[i])
    )
    rows = [rows[i] for i in order]

    for r in rows:
        cmd = ["unjar", "-b", r[0], "-p", r[-1], domain]
        rep = subprocess.run([*cmd, "-f", "json"], capture_output=True, text=True, check=False)
        if rep.returncode != 0 or login not in {c["name"] for c in json.loads(rep.stdout)}:
            continue

        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([*cmd, "-o", str(out)], check=True, capture_output=True)
        out.chmod(0o600)
        return out
    return None


def youtube_cookies(out: Path) -> Path | None:
    """YouTube's cookies.txt from the browser profile logged in to it; see browser_cookies."""
    return browser_cookies("youtube.com", "SAPISID", out)
