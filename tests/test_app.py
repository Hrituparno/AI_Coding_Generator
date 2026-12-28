"""The page, driven without a browser, a Gemini key or a database."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "AI_Coding_Generator.py")


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)  # ignore a real .env
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.delenv("MONGODB_URI", raising=False)


@pytest.fixture
def agents(monkeypatch):
    """Stand in for the four agents' answers."""
    answers = ["the plan", "def reverse(s): ...", "no bugs", "looks good"]
    result = SimpleNamespace(tasks_output=[SimpleNamespace(raw=a) for a in answers])
    kickoff = MagicMock(return_value=result)
    monkeypatch.setattr("crewai.Crew.kickoff", kickoff)
    return kickoff


def open_page():
    return AppTest.from_file(APP, default_timeout=60).run()


def test_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY")
    page = open_page()
    assert not page.exception
    assert "GOOGLE_API_KEY" in page.error[0].value


def test_every_agents_work_is_shown(agents):
    page = open_page().button[0].click().run()
    assert not page.exception
    assert [t.label for t in page.tabs] == ["Plan", "Code", "Bug report", "Review"]
    assert page.tabs[1].markdown[0].value == "def reverse(s): ..."


def test_empty_description_is_refused(agents):
    page = open_page()
    page.text_area[0].set_value("   ")
    page.button[0].click().run()
    assert page.error
    agents.assert_not_called()


def test_model_failure_is_reported(agents):
    agents.side_effect = RuntimeError("quota exceeded")
    page = open_page().button[0].click().run()
    assert not page.exception
    assert "quota exceeded" in page.error[0].value


def test_unreachable_database_does_not_stop_the_app(monkeypatch, agents):
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:1/?serverSelectionTimeoutMS=100")
    monkeypatch.setattr("pymongo.MongoClient", MagicMock(side_effect=ConnectionError("refused")))
    page = open_page()
    assert "won't be saved" in page.warning[0].value
    page.button[0].click().run()
    assert page.tabs


def test_task_is_saved(monkeypatch, agents):
    client = MagicMock()
    monkeypatch.setenv("MONGODB_URI", "mongodb://example")
    monkeypatch.setattr("pymongo.MongoClient", lambda *a, **k: client)
    page = open_page().button[0].click().run()
    assert not page.exception
    saved = client["ai_coding_db"]["coding_tasks"].insert_one.call_args[0][0]
    assert saved["result"]["Code"] == "def reverse(s): ..."
