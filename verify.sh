set -eu
export UV_OFFLINE=1 PATH="$PWD/.venv/bin:$PATH"
ruff check .
ruff format --check .
python -m pytest -q
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python -m local_knowledge_assistant.lexical "$tmp"
for mode in AND OR; do
  cmp "$tmp/$mode.json" "eval/lexical/results/$mode.json"
done
