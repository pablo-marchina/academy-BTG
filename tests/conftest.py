from __future__ import annotations

import os
import tempfile
from pathlib import Path

from pytest import fixture

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_PYTEST_TMP = Path("C:/tmp/academy-BTG-pytest")
_PYTEST_TMP.mkdir(parents=True, exist_ok=True)

# Keep tests away from local delivery/demo artifacts and from Windows temp
# folders that may be locked down on lab machines.
os.environ.setdefault("TMP", str(_PYTEST_TMP))
os.environ.setdefault("TEMP", str(_PYTEST_TMP))
os.environ.setdefault("TMPDIR", str(_PYTEST_TMP))
tempfile.tempdir = str(_PYTEST_TMP)
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_PYTEST_TMP / 'btg_intelligence_test.db').resolve()}")


@fixture(scope="session", autouse=True)
def setup_db():
    from src.db.engine import init_db
    init_db()
