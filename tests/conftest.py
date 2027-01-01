from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def project_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def data_dir(project_root: Path) -> Path:
    return project_root / "test_data"


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


def resume_bytes(data_dir: Path, relative: str) -> bytes:
    return (data_dir / relative).read_bytes()


def jd_text(data_dir: Path, name: str) -> str:
    return (data_dir / "jds" / name).read_text(encoding="utf-8")
