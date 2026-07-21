import sys
from pathlib import Path

import pytest

# Allow `import carfinder` when pytest is run from anywhere in the repo
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from carfinder.db import Database  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def db(tmp_path):
    with Database(path=tmp_path / "test.db") as database:
        yield database


@pytest.fixture
def fixtures_dir():
    return FIXTURES
