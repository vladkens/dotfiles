import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .cookies import youtube_cookies


def ytdlp(flags: list[str], url: str, name: str):
    """yt-dlp of the calling uv script into `name`.%(ext)s with the browser's YouTube cookies;
    prints the file's path relative to the working directory."""
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, "-m", "yt_dlp", "--quiet", "--no-warnings", "--no-playlist", *flags]
        if cookies := youtube_cookies(Path(tmp) / "cookies.txt"):
            cmd += ["--cookies", str(cookies)]
        # yt-dlp solves YouTube's JS challenges with deno by default.
        if not shutil.which("deno") and shutil.which("node"):
            cmd += ["--js-runtimes", "node"]

        cmd += ["-o", f"{name}.%(ext)s", "--print", "after_move:filepath", url]
        rep = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, check=False)
        if rep.returncode != 0:
            raise SystemExit(rep.returncode)

    path = Path(rep.stdout.strip())
    print(path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path)
