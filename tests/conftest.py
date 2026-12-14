import os
import sys
from pathlib import Path

if (Path(sys.prefix) / "Lib/site-packages/playwright/driver/package/.local-browsers").exists():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")
