import os


def crash_point(name: str) -> None:
    """Kill the process on the spot if CRASH_AT equals this point's name.

    os._exit skips except, finally and every `with` cleanup, like a power cut.
    Anything not committed yet is lost, which is exactly what the tests check.
    """
    if os.environ.get("CRASH_AT") == name:
        print(f"CRASH at {name}", flush=True)
        os._exit(1)
