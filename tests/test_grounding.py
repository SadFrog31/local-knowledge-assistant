"""Randomized grounding checks on a synthetic corpus. Offline, no model, fixed seeds."""

import random

import pytest

from local_knowledge_assistant import ollama
from local_knowledge_assistant.answer import ask, candidates, evidence_for, validate
from local_knowledge_assistant.index import index
from local_knowledge_assistant.service import terms

VOCAB = [
    "amber", "basalt", "cobalt", "dune", "ember", "fjord", "garnet", "harbor",
    "indigo", "jasper", "kelp", "lagoon", "marble", "nectar", "obsidian", "prism",
    "quartz", "riddle", "saffron", "tundra", "umber", "velvet", "willow", "zephyr",
]  # fmt: skip


def sentence(rng):
    return " ".join(rng.sample(VOCAB, rng.randint(3, 6)))


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    rng = random.Random(1234)
    root = tmp_path_factory.mktemp("corpus")
    for i in range(4):
        lines = [f"# Guide {i}", ""]
        for j in range(3):
            lines += [f"## Part {j}", ""]
            lines += [sentence(rng) for _ in range(rng.randint(3, 6))] + [""]
        (root / f"guide{i}.md").write_text("\n".join(lines) + "\n")
    for i in range(3):
        lines = []
        for j in range(3):
            lines += [f"def fn_{i}_{j}():"]
            lines += [f'    note_{k} = "{sentence(rng)}"' for k in range(4)]
            lines += ["    return None", ""]
        (root / f"mod{i}.py").write_text("\n".join(lines) + "\n")
    db = root.parent / "grounding.sqlite"
    index(root, db)
    return root, db


def test_validate_fuzz(corpus):
    _, db = corpus
    rng = random.Random(20240601)
    pools = []
    for word in VOCAB[:12]:
        hits, evidence = evidence_for(candidates(db, word, "OR"))
        if evidence:
            pools.append((hits, evidence))
    assert pools

    def number(evidence, source):
        known = evidence.get(source) if isinstance(source, str) else None
        keys = [int(k) for k in known or ["0"]]
        lo, hi = min(keys), max(keys)
        return rng.choice(
            [
                lo, hi, rng.randint(lo, hi), lo - 1, hi + 1, 0, -rng.randint(1, 50),
                10**30, 2**63, True, False, float(lo), None, str(lo), [lo], {},
            ]
        )  # fmt: skip

    outcomes = {"abstain": 0, "answer": 0, "failure": 0}
    for n in range(4000):
        seed = f"20240601#{n}"
        hits, evidence = rng.choice(pools)
        source = rng.choice(
            [*evidence, *evidence, "", "S9", "s1", "S1 ", None, 1, True, ["S1"]]
        )
        choice = {"source": source, "start": number(evidence, source)}
        choice["end"] = rng.choice([choice["start"], number(evidence, source)])
        mutation = rng.random()
        if mutation < 0.06:
            del choice[rng.choice(list(choice))]
        elif mutation < 0.12:
            choice["extra"] = 1
        elif mutation < 0.14:
            choice = rng.choice([None, [], "S1", 3, [choice]])
        try:
            result = validate(choice, hits, evidence)
        except ollama.Failure as exc:
            assert str(exc) in {"invalid_response", "invalid_citation"}, seed
            outcomes["failure"] += 1
            continue
        if result is None:
            assert choice == {"source": "", "start": 0, "end": 0}, (seed, choice)
            assert type(choice["start"]) is int and type(choice["end"]) is int, seed
            outcomes["abstain"] += 1
            continue
        answer, citation = result
        start, end = citation["start"], citation["end"]
        lines = evidence[choice["source"]]
        msg = (seed, choice)
        assert type(start) is int and type(end) is int, msg
        assert (start, end) == (choice["start"], choice["end"]), msg
        assert start <= end, msg
        assert str(start) in lines and str(end) in lines, msg
        assert answer == "\n".join(lines[str(k)] for k in range(start, end + 1)), msg
        assert citation["path"] == hits[choice["source"]]["path"], msg
        outcomes["answer"] += 1
    # Sanity: the generator reaches every branch.
    assert all(outcomes.values()), outcomes


def test_validate_abstain_only_exact_form(corpus):
    _, db = corpus
    hits, evidence = evidence_for(candidates(db, "amber", "OR"))
    assert validate({"source": "", "start": 0, "end": 0}, hits, evidence) is None
    for bad in (
        {"source": "", "start": 0, "end": 1},
        {"source": "", "start": 1, "end": 1},
        {"source": "", "start": False, "end": False},
        {"source": "", "start": 0.0, "end": 0.0},
    ):
        with pytest.raises(ollama.Failure):
            validate(bad, hits, evidence)


def questions(root):
    """Seeded questions built from corpus lines, plus unanswerable ones."""
    rng = random.Random(777)
    pool = []
    for path in sorted(root.glob("*")):
        for line in path.read_text().split("\n"):
            words = sorted(terms(line) & set(VOCAB))
            if len(words) >= 3:
                pool.append(words)
    answerable = []
    for _ in range(30):
        words = rng.choice(pool)
        answerable.append("How does " + " ".join(rng.sample(words, rng.randint(1, 3))))
    unanswerable = [
        "What is the xyzzy plugh",
        "Where is quuxfrobnicate",
        "Who owns zorblax wibble",
        "the of in",
    ] + [f"Why qwertyuiop{i} asdfghjkl{i}" for i in range(6)]
    return answerable, unanswerable


@pytest.mark.parametrize("operator", ["AND", "OR"])
def test_answers_are_exact_file_lines(corpus, operator):
    root, db = corpus
    answerable, unanswerable = questions(root)
    answered = abstained = 0
    for question in answerable + unanswerable:
        result = ask(db, question, operator, backend="lexical")
        msg = (operator, question)
        if result["abstained"]:
            abstained += 1
            assert result["answer"] == "not found", msg
            assert result["citations"] == [], msg
            assert result["model"] is None, msg
            continue
        answered += 1
        assert question not in unanswerable, msg
        assert len(result["citations"]) == 1, msg
        citation = result["citations"][0]
        # Index lines are 1-based and inclusive on both ends, so the cited text
        # is file lines start..end, i.e. lines[start - 1 : end] of the file on
        # disk. The corpus uses "\n" endings, so joining with "\n" is exact.
        lines = (root / citation["path"]).read_bytes().decode().split("\n")
        assert 1 <= citation["start"] <= citation["end"] <= len(lines), (msg, citation)
        expected = "\n".join(lines[citation["start"] - 1 : citation["end"]])
        assert result["answer"] == expected, (msg, citation)
        assert result["model"] is None, msg
    # Every generated answerable question is answered, every unanswerable one abstains.
    assert (answered, abstained) == (len(answerable), len(unanswerable)), operator
