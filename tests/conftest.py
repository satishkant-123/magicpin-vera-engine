from __future__ import annotations

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.state import app_state

ROOT = Path(__file__).resolve().parent.parent
EXPANDED = ROOT / "expanded"


@pytest.fixture(autouse=True)
def reset_state():
    app_state.reset()
    yield
    app_state.reset()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def load_category(slug: str) -> dict:
    return json.loads((EXPANDED / "categories" / f"{slug}.json").read_text())


def load_merchant(mid: str) -> dict:
    return json.loads((EXPANDED / "merchants" / f"{mid}.json").read_text())


def load_customer(cid: str) -> dict:
    return json.loads((EXPANDED / "customers" / f"{cid}.json").read_text())


def load_trigger(tid: str) -> dict:
    return json.loads((EXPANDED / "triggers" / f"{tid}.json").read_text())
