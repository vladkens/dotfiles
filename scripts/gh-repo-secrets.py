#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

"""Usage: scripts/gh-repo-secrets.py [REPO] [--ref BRANCH]

Sets the secrets a GitHub repo's CI uses and lacks, each one pasted, taken from the clipboard or
read from a file. REPO defaults to the repo of the current directory; the secrets used are the
`secrets.X` its workflows name on the default branch, or on BRANCH. A secret already set stays
untouched, so it is safe to repeat. Values reach `gh secret set` through stdin: never shown, never
written to a file.

SHIPO_UPDATE_KEY is made here by `shipo keygen`: the working key goes to the repo, the spare is
shown once for the password manager, and both public keys are printed for the app.
"""

import base64
import os
import re
import subprocess
import sys
import tempfile
import termios
from pathlib import Path

OWNER = "vladkens"

# Each secret: what it is, and whether a file given for it is base64-encoded (APPLE_CERTIFICATE
# is the .p12's bytes as base64 text). "keygen" is made here.
SECRETS = {
    "APPLE_CERTIFICATE": ("base64", "Developer ID certificate: text starting with MII, or a .p12"),
    "APPLE_CERTIFICATE_PASSWORD": ("text", "its password"),
    "APPLE_API_KEY": ("text", "App Store Connect API key: -----BEGIN PRIVATE KEY----- …"),
    "APPLE_API_KEY_ID": ("text", "its key ID, 10 characters"),
    "APPLE_API_ISSUER": ("text", "Issuer ID, a UUID"),
    "HOMEBREW_REPO_TOKEN": ("text", "GitHub token that can push to vladkens/homebrew-tap"),
    "SHIPO_UPDATE_KEY": ("keygen", "update feed key: made now, nothing to paste"),
}

PAD = "  "


def gh(*args: str, input: str | None = None, missing_ok: bool = False) -> str | None:
    r = subprocess.run(["gh", *args], input=input, capture_output=True, text=True, check=False)
    if r.returncode == 0:
        return r.stdout

    if missing_ok and "HTTP 404" in r.stderr:
        return None

    sys.exit(f"gh {' '.join(args[:3])}: {r.stderr.strip()}")


def used(repo: str, ref: str | None) -> list[str]:
    """The secrets the repo's workflows name, in the order they first appear."""
    q = f"?ref={ref}" if ref else ""
    paths = gh(
        "api", f"repos/{repo}/contents/.github/workflows{q}", "--jq", ".[].path", missing_ok=True
    )
    names = []
    for path in (paths or "").split():
        raw = gh(
            "api", f"repos/{repo}/contents/{path}{q}", "-H", "Accept: application/vnd.github.raw"
        )
        names += re.findall(r"secrets\.(\w+)", raw)

    return [n for n in dict.fromkeys(names) if n != "GITHUB_TOKEN"]


def read(prompt: str) -> str:
    """A line typed or pasted, shown as up to 6 stars. Read raw: a terminal's own line holds 1024
    bytes, and a longer paste, such as a certificate, never takes the Enter."""
    if not sys.stdin.isatty():
        return input(prompt).strip()

    print(prompt, end="", flush=True)
    fd = sys.stdin.fileno()
    cooked = termios.tcgetattr(fd)
    raw = termios.tcgetattr(fd)
    raw[3] &= ~(termios.ICANON | termios.ECHO)
    raw[6][termios.VMIN], raw[6][termios.VTIME] = 1, 0
    termios.tcsetattr(fd, termios.TCSANOW, raw)
    lines, line, stars = [], bytearray(), 0
    try:
        while True:
            c = os.read(fd, 1)
            if c in (b"\x7f", b"\b"):
                del line[-1:]
            elif c not in (b"\n", b"\r", b""):
                line += c

            n = min(6, len(line) + sum(map(len, lines)))
            print("*" * (n - stars) + "\b \b" * (stars - n), end="", flush=True)
            stars = n
            if c not in (b"\n", b"\r", b""):
                continue

            lines.append(line.decode().strip())
            line = bytearray()
            # A pasted key spans lines: read on to its -----END line.
            if c and lines[0].startswith("-----BEGIN") and "-----END" not in lines[-1]:
                continue

            break
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, cooked)

    print()
    return "\n".join(lines)


def ask(kind: str) -> str | None:
    while True:
        answer = read(f"{PAD}› ")
        if answer == "-":
            return None

        if not answer:
            value = subprocess.run(
                ["pbpaste"], capture_output=True, text=True, check=False
            ).stdout.strip()
            subprocess.run(["pbcopy"], input="", text=True, check=False)  # nothing secret left
            if value:
                return value

            print(f"{PAD}✗ the clipboard is empty")
            continue

        # A file dropped on the terminal comes quoted or with its spaces escaped.
        path = Path(answer.strip("'\"").replace("\\ ", " ")).expanduser()
        if len(answer) < 1024 and path.is_file():
            data = path.read_bytes()
            return base64.b64encode(data).decode() if kind == "base64" else data.decode()

        return answer


def pem(text: str) -> str:
    """A key kept on one line, as a password manager's field keeps it, back in PEM's lines. A
    copy from JSON or an .env file keeps its quotes and its line breaks as \\n."""
    text = text.strip().strip("'\"").replace("\\n", "\n")
    m = re.fullmatch(
        r"\s*(-----BEGIN [A-Z ]+-----)(.*?)(-----END [A-Z ]+-----)\s*", text, re.DOTALL
    )
    if not m:
        return text

    body = "".join(m[2].split())
    return "\n".join([m[1], *(body[i : i + 64] for i in range(0, len(body), 64)), m[3]]) + "\n"


def private_key(text: str) -> bool:
    if not text.startswith("-----BEGIN PRIVATE KEY-----"):
        return False

    r = subprocess.run(
        ["openssl", "pkey", "-noout"], input=text.encode(), capture_output=True, check=False
    )
    return r.returncode == 0


def certificate(p12: str, password: str) -> str | None:
    """Whose certificate it is and until when, or None if the password doesn't open it."""
    env = os.environ | {"P12_PASSWORD": password}
    for legacy in (["-legacy"], []):  # an older .p12 needs OpenSSL 3's -legacy; LibreSSL lacks it
        r = subprocess.run(
            ["openssl", "pkcs12", "-nokeys", "-passin", "env:P12_PASSWORD", *legacy],
            input=base64.b64decode(p12),
            env=env,
            capture_output=True,
            check=False,
        )
        if r.returncode == 0:
            break
    else:
        return None

    r = subprocess.run(
        ["openssl", "x509", "-noout", "-subject", "-enddate", "-nameopt", "multiline"],
        input=r.stdout,
        capture_output=True,
        check=False,
    )
    out = r.stdout.decode()
    name = re.search(r"commonName\s*=\s*(.+)", out)
    until = re.search(r"notAfter=(.+)", out)
    return f"{name[1].strip() if name else '?'}, valid until {until[1].strip() if until else '?'}"


def keygen(repo: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work, spare = Path(tmp, "update.key"), Path(tmp, "update-spare.key")
        r = subprocess.run(
            ["shipo", "keygen", work, spare], capture_output=True, text=True, check=False
        )
        if r.returncode:
            sys.exit(f"shipo keygen: {r.stderr.strip()}")

        # shipo prints "<file>: <public key>" per key, in the order given.
        public = [line.rsplit(": ", 1)[1] for line in r.stdout.splitlines()]
        gh("secret", "set", "SHIPO_UPDATE_KEY", "-R", repo, input=work.read_text().strip())
        print(f"{PAD}✓ set the working key")
        print(f"{PAD}Spare key, save it in the password manager (shown once, kept nowhere):")
        print(f"{PAD}  {spare.read_text().strip()}")
        print(f"{PAD}Public keys for the app, the working one first:")
        print(f'{PAD}  &["{public[0]}", "{public[1]}"]')
        input(f"{PAD}Saved the spare key? Press Enter to go on › ")


def main() -> None:
    args = sys.argv[1:]
    ref = None
    if "--ref" in args:
        i = args.index("--ref")
        if i + 1 == len(args):
            sys.exit(__doc__)

        ref = args.pop(i + 1)
        del args[i]

    if len(args) > 1 or any(a.startswith("-") for a in args):
        sys.exit(__doc__)

    if args:
        repo = args[0] if "/" in args[0] else f"{OWNER}/{args[0]}"
    else:
        repo = gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner").strip()

    needed = used(repo, ref)
    have = set(gh("secret", "list", "-R", repo, "--json", "name", "--jq", ".[].name").split())
    missing = [n for n in needed if n not in have]
    where = f"{repo} ({ref})" if ref else repo
    if not missing:
        print(
            f"{where}: all {len(needed)} secrets set" if needed else f"{where}: CI uses no secrets"
        )
        return

    print(f"{where}: {len(missing)} of {len(needed)} secrets to set")
    if done := [n for n in needed if n in have]:
        print(f"already set: {', '.join(done)}")

    print("\nPaste each value and press Enter; it isn't shown.")
    print("Enter alone takes the clipboard, a file path reads the file, - skips.")
    values = {}
    for i, name in enumerate(missing, 1):
        kind, hint = SECRETS.get(name, ("text", "see the workflow"))
        print(f"\n[{i}/{len(missing)}] {name}\n{PAD}{hint}")
        if kind == "keygen":
            keygen(repo)
            continue

        value = ask(kind)
        value = value and pem(value)
        while value and name == "APPLE_CERTIFICATE_PASSWORD" and "APPLE_CERTIFICATE" in values:
            if who := certificate(values["APPLE_CERTIFICATE"], value):
                print(f"{PAD}✓ opens the certificate: {who}")
                break

            print(f"{PAD}✗ doesn't open the certificate, try again")
            value = ask(kind)
            value = value and pem(value)

        # rcodesign takes only an unencrypted PKCS#8 key, the .p8 as Apple gives it.
        while value and name == "APPLE_API_KEY" and not private_key(value):
            print(f"{PAD}✗ not a private key, try again")
            value = ask(kind)
            value = value and pem(value)

        if value is None:
            print(f"{PAD}– skipped")
            continue

        gh("secret", "set", name, "-R", repo, input=value)
        values[name] = value
        print(f"{PAD}✓ set, {len(value)} characters")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped; what is set stays set, a new run asks for the rest")
        sys.exit(130)
