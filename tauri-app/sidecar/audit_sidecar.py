#!/usr/bin/env python3
"""Legacy entry point (pre-NDJSON). Kept for migration safety only.

The Anexo v1.0 sidecar is ``main.py`` next to this file (NDJSON v1,
``--healthcheck``). This shim preserves the old one-shot protocol
(one JSON request in, progress/result/error lines out) for any caller
that has not moved to the Rust NDJSON supervisor yet. New code MUST
spawn ``main.py`` / the packaged ``anexo-sidecar`` binary instead.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from main import legacy_main  # noqa: E402

if __name__ == "__main__":
    sys.exit(legacy_main())
