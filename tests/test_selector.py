"""Model-free lexical selector (the API default) and its CLI exposure."""

import json
import subprocess
from pathlib import Path

import pytest

from local_knowledge_assistant import ollama
from local_knowledge_assistant.answer import ask
from local_knowledge_assistant.index import index
from local_knowledge_assistant.service import lexical, sufficient

QUESTION = "How does cache invalidation work?"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.sqlite"
    index(Path(__file__).parent / "fixtures", path)
    return path


def test_picks_line_with_most_question_terms():
    evidence = {
        "S1": {"3": "Cache size", "4": "Discard expired cache entries before reading."}
    }
    assert lexical("discard expired cache entries", evidence) == {
        "source": "S1",
        "start": 4,
        "end": 4,
    }


def test_skips_markdown_headings():
    evidence = {"S1": {"3": "# Cache invalidation", "4": "Unrelated text."}}
    assert lexical("cache invalidation", evidence) is None


def test_requires_half_of_question_terms():
    evidence = {"S1": {"1": "Cache entries expire."}}
    # 1 of 4 content terms matches: below the half threshold.
    assert lexical("cache rotation window policy", evidence) is None
    # 2 of 4 content terms match: exactly half is enough.
    assert lexical("cache entries rotation policy", evidence) == {
        "source": "S1",
        "start": 1,
        "end": 1,
    }


def test_prefers_fewer_extra_words_on_ties():
    evidence = {
        "S1": {"1": "Cache entries expire after many long minutes here."},
        "S2": {"7": "Cache entries expire."},
    }
    assert lexical("cache entries expire", evidence) == {
        "source": "S2",
        "start": 7,
        "end": 7,
    }


def test_stop_words_only_selects_nothing():
    assert lexical("How does you work?", {"S1": {"1": "You work."}}) is None


def test_guard_requires_three_quarters_coverage():
    assert sufficient("cache entries expire", "Cache entries expire.")
    assert not sufficient("cache entries expire daily", "Cache entries.")
    assert not sufficient("how does", "anything")


def test_lexical_backend_answers_without_model(db, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("lexical backend must not call a model")

    monkeypatch.setattr(ollama, "generate", forbidden)
    result = ask(db, "Discard expired entries", backend="lexical")
    assert result["answer"] == "Discard expired entries before reading."
    assert result["citations"][0]["path"] == "guide/cache.md"
    assert (result["citations"][0]["start"], result["citations"][0]["end"]) == (4, 4)
    assert result["abstained"] is False and result["model"] is None


def test_lexical_backend_abstains_when_selector_declines(db, monkeypatch):
    monkeypatch.setattr(ollama, "generate", None)
    # Retrieval finds the cache passage, but no line covers half the terms.
    result = ask(db, "cache owner team escalation contact", "OR", "lexical")
    assert result["abstained"] is True and result["answer"] == "not found"
    assert not result["citations"]


def test_invalid_backend_rejected(db):
    with pytest.raises(ValueError):
        ask(db, QUESTION, backend="cloud")


def test_cli_lexical_backend_and_operator(db):
    result = subprocess.run(
        [
            "lka",
            "--db",
            str(db),
            "ask",
            "--backend",
            "lexical",
            "--operator",
            "OR",
            "-",
        ],
        input="Discard expired entries",
        text=True,
        capture_output=True,
        check=True,
    )
    reply = json.loads(result.stdout)
    assert reply["citations"][0]["start"] == 4
    assert reply["model"] is None
