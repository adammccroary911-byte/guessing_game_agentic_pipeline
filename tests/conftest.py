"""Point the app at a throwaway Chroma folder before it is imported."""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHROMA_PATH", tempfile.mkdtemp(prefix="guess-test-"))
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
