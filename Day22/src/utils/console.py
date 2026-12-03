"""Console helpers shared by command-line entry points."""

import sys


def configure_utf8_output() -> None:
    """Use UTF-8 on Windows so Vietnamese text and status symbols never crash."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, OSError, ValueError):
                # Captured streams in IDEs/test runners may not be reconfigurable.
                pass

