import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import obsidian
import long_term_memory
import project_manager


@pytest.fixture
def vault(tmp_path, monkeypatch):
    root = (tmp_path / "vault").resolve()
    root.mkdir()
    monkeypatch.setattr(obsidian, "VAULT_PATH", root)
    monkeypatch.setattr(long_term_memory, "VAULT_PATH", root)
    return root


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(project_manager, "DB_PATH", tmp_path / "test.db")
    project_manager.initialize_database()
