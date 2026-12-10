"""Run the local CPU renderer in a time-bounded child process."""
import os
from pathlib import Path
import subprocess
import sys

from .studio_contract import StudioSnapshot

MAX_BYTES = 12 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[2]


class GenerationFailed(Exception):
    """The local renderer failed or exceeded its bounds."""


def generate_artifact(snapshot: StudioSnapshot, timeout: int) -> bytes:
    # The child receives only the frozen snapshot and platform/font settings.
    allowed = {"systemroot", "windir", "temp", "tmp", "tmpdir", "lang", "lc_all",
               "localappdata", "path", "fontconfig_path", "gothi_arabic_font"}
    environment = {k: v for k, v in os.environ.items() if k.lower() in allowed}
    executable = sys.executable
    if sys.platform == "win32" and sys.prefix != sys.base_prefix:
        # The Windows venv redirector starts another process. Launch Python itself
        # so timeout termination always targets the process doing the rendering.
        executable = sys._base_executable
        environment["__PYVENV_LAUNCHER__"] = sys.executable
    try:
        result = subprocess.run(
            [executable, "-m", "backend.gothi.studio_worker"],
            input=snapshot.model_dump_json().encode("utf-8"), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, cwd=ROOT, env=environment, timeout=timeout, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GenerationFailed() from exc
    if not 0 < len(result.stdout) <= MAX_BYTES:
        raise GenerationFailed()
    return result.stdout


def main() -> int:
    from .studio_render import render
    snapshot = StudioSnapshot.model_validate_json(sys.stdin.buffer.read())
    data = render(snapshot)
    if not 0 < len(data) <= MAX_BYTES:
        return 1
    sys.stdout.buffer.write(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
