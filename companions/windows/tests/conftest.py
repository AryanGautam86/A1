import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(autouse=True)
def no_real_windows(monkeypatch):
    """Tests never find, bring forward or type into the windows on this computer."""
    import system

    monkeypatch.setattr(system, "_windows", lambda: [])
