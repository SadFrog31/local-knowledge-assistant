import re
from time import perf_counter

from . import ollama
from .retrieval import search

STOP = {
    "a",
    "an",
    "the",
    "how",
    "what",
    "when",
    "where",
    "why",
    "who",
    "which",
    "does",
    "do",
    "did",
    "is",
    "are",
    "was",
    "were",
    "can",
    "should",
    "would",
    "i",
    "we",
    "you",
    "to",
    "of",
    "in",
    "on",
    "for",
    "with",
    "work",
    "works",
}


def candidates(db, question, operator="AND"):
    words = [w for w in re.findall(r"\w+", question) if w.casefold() not in STOP]
    if not words:
        return []
    return search(db, " ".join(words), operator)


def evidence_for(rows):
    hits = {}
    evidence = {}
    remaining = 4000
    for hit in rows[:3]:
        label = f"S{len(hits) + 1}"
        lines = {}
        for number, line in enumerate(
            hit["body"].rstrip("\n").split("\n"), hit["start"]
        ):
            size = len(line.encode()) + 12
            if size > remaining:
                break
            lines[str(number)] = line
            remaining -= size
        if lines:
            hits[label] = hit
            evidence[label] = lines
    return hits, evidence


def validate(choice, hits, evidence):
    if not isinstance(choice, dict) or set(choice) != {"source", "start", "end"}:
        raise ollama.Failure("invalid_response")
    source, start, end = choice["source"], choice["start"], choice["end"]
    if not isinstance(source, str) or type(start) is not int or type(end) is not int:
        raise ollama.Failure("invalid_response")
    if source == "" and start == end == 0:
        return None
    lines = evidence.get(source, {})
    if str(start) not in lines or str(end) not in lines or start > end:
        raise ollama.Failure("invalid_citation")
    answer = "\n".join(lines[str(n)] for n in range(start, end + 1))
    if not answer.strip():
        raise ollama.Failure("invalid_citation")
    citation = {
        key: hits[source][key]
        for key in ("id", "path", "digest", "revision", "dirty", "committed")
    }
    return answer, dict(citation, start=start, end=end)


def ask(db, question, operator="AND", backend="ollama"):
    if not question.strip() or len(question.encode()) > 512:
        raise ValueError("Provide a question of 1–512 UTF-8 bytes")
    if backend not in ("ollama", "lexical"):
        raise ValueError("Invalid backend")
    hits, evidence = evidence_for(candidates(db, question, operator))
    result = {"answer": "not found", "citations": [], "abstained": True, "model": None}
    if not evidence:
        return result
    if backend == "lexical":
        # Same model-free selector as the API default; imported here because
        # service imports this module.
        from .service import lexical

        choice = lexical(question, evidence)
        validated = validate(choice, hits, evidence) if choice else None
        if validated:
            answer, citation = validated
            result.update(answer=answer, citations=[citation], abstained=False)
        return result
    trace = {"model": ollama.MODEL, "provider_cost_usd": 0, "error": None}
    result["model"] = trace
    before = perf_counter()
    try:
        choice = ollama.generate(question, evidence, trace)
        validated = validate(choice, hits, evidence)
        if validated:
            answer, citation = validated
            result.update(answer=answer, citations=[citation], abstained=False)
    except ollama.Failure as exc:
        # A provider or validation failure is not a deliberate abstention.
        trace["error"] = str(exc)
        result.update(answer=None, abstained=False)
    finally:
        trace["latency_ms"] = round((perf_counter() - before) * 1000, 2)
    return result
