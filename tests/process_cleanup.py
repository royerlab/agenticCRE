"""Assertions for subprocess cleanup tests."""
import os
from pathlib import Path
import sys
import time


def assert_child_stopped(pid, timeout):
    """Allow a reaped child or a Linux zombie, but fail on a surviving child."""
    deadline = time.monotonic() + timeout
    stat_file = Path(f"/proc/{pid}/stat")
    while True:
        try:
            if sys.platform == "linux":
                # The process name in parentheses can contain spaces and ')'.
                state = stat_file.read_bytes().rsplit(b") ", 1)[1].split()[0]
                if state == b"Z":
                    return
            else:
                os.kill(pid, 0)
        except (FileNotFoundError, ProcessLookupError):
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f"child PID {pid} survived cleanup")
        time.sleep(0.02)
