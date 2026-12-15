import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from pipeline import issues

if (Path(sys.prefix) / "Lib/site-packages/playwright/driver/package/.local-browsers").exists():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")


@pytest.fixture
def workspace(monkeypatch):
    with TemporaryDirectory() as folder:
        path = Path(folder)
        monkeypatch.setattr(issues, "LOG", path / "log")
        yield path
