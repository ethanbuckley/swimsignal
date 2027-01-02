"""One call run in a Python of its own, so that a native crash in it cannot end the site build.

Three builds died with exit 139 (a segmentation fault) on 29 and 31 December 2026 and 1 January 2027, and nothing was
published. By the times in their logs and in the next builds' saved figures, each was reading Open-Meteo's weather files
(hourly.py's OmFileReader, native code) when it died. That is where it crashed, as far as timing shows; why is not known.

So the two reads that use those files run here (hourly.write, coast_hours.start). A child that dies is run once more, and
every death is put in `notes`, which the build raises as a warning. The child prints its Python stacks as it dies.
"""

from __future__ import annotations

import faulthandler
import logging
import pickle
import subprocess
import sys
import tempfile
import time
from pathlib import Path

log = logging.getLogger(__name__)
TRIES = 2


class Crashed(RuntimeError):
    pass


def call(func, *args, timeout: float, notes: list[str]):
    """func(*args), both picklable, in a new interpreter. `timeout` is for all the tries together. An exception func
    raised is raised here and not tried again. Crashed after TRIES deaths."""
    end = time.monotonic() + timeout
    with tempfile.TemporaryDirectory() as tmp:
        ask, answer = Path(tmp) / "ask", Path(tmp) / "answer"
        ask.write_bytes(pickle.dumps((func, args)))
        for n in range(1, TRIES + 1):
            answer.unlink(missing_ok=True)
            sys.stdout.flush()
            code = subprocess.run([sys.executable, "-m", "dipcast.apart", str(ask), str(answer)],
                                  timeout=max(end - time.monotonic(), 1), check=False).returncode
            if code == 0 and answer.exists():
                ok, got = pickle.loads(answer.read_bytes())
                if ok:
                    return got
                raise got
            how = f"signal {-code}" if code < 0 else f"exit {code}"
            notes.append(f"{func.__module__}.{func.__name__} crashed ({how}), try {n} of {TRIES}")
            log.warning("%s", notes[-1])
    raise Crashed(notes[-1])


def main(ask: str, answer: str) -> None:
    faulthandler.enable()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    func, args = pickle.loads(Path(ask).read_bytes())
    try:
        got = (True, func(*args))
    except Exception as e:  # noqa: BLE001 - the caller decides what it means
        got = (False, RuntimeError(f"{type(e).__name__}: {e}"))   # always picklable
    Path(answer).write_bytes(pickle.dumps(got))


if __name__ == "__main__":
    main(*sys.argv[1:])
