import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "problem1"))

import mock_api  # noqa: E402


@pytest.fixture(scope="session")
def api_url():
    server, url = mock_api.start_in_background()
    yield url
    server.shutdown()
