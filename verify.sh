set -eu
export UV_OFFLINE=1 PATH="$PWD/.venv/bin:$PATH"
ruff check .
ruff format --check .
python -m pytest -q
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# Replay the exact implementation whose source digest the original gate trusts.
git archive 4e369633b2e60c87494c4b6f08de025df926d708 src | tar -x -C "$tmp"
PYTHONPATH="$tmp/src" python -m local_knowledge_assistant.lexical "$tmp"
for mode in AND OR; do
  cmp "$tmp/$mode.json" "eval/lexical/results/$mode.json"
done
python -m local_knowledge_assistant.benchmark > "$tmp/v2.json"
cmp "$tmp/v2.json" eval/lexical-v2/report.json
