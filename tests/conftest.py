from __future__ import annotations

import os
import tempfile
import getpass
from pathlib import Path

from pytest import fixture

_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _tmp_utilizavel(caminho: Path) -> bool:
    try:
        caminho.mkdir(parents=True, exist_ok=True)
        probe = caminho / ".write_probe"
        probe.write_text("ok")
        probe.unlink()
        list(caminho.iterdir())
        pytest_parent = caminho / f"pytest-of-{getpass.getuser()}"
        if pytest_parent.exists():
            list(pytest_parent.iterdir())
        return True
    except OSError:
        return False


_PYTEST_TMP = next(
    caminho
    for caminho in [Path("C:/tmp/academy-BTG-pytest"), _PROJECT_ROOT / ".pytest_tmp"]
    if _tmp_utilizavel(caminho)
)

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
