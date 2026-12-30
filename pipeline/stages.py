"""What build_resort.py shares with the modules that hold a stage of their own (sign_gen.py)."""
import os


class Failed(Exception):
    """a stage failed; the message says what to do"""


def warn(msg):
    print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"  warning: {msg}", flush=True)
