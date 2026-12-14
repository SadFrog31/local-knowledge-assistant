#!/usr/bin/env bash
# Run from the repository root with a local Ollama daemon already provisioned.
set -euo pipefail
umask 077
file=${1:-data/squad.json}
export LKA_OLLAMA_TRANSPORT=${LKA_OLLAMA_TRANSPORT:-wsl}
if [[ ! -f $file ]]; then
    echo "Missing SQuAD data. See eval/application-v1/README.md." >&2
    exit 2
fi
run=$(mktemp -d)
echo "New reports in $run"
for split in dev held; do
    .venv/bin/python -m local_knowledge_assistant.application_eval "$file" "$split" --operator OR --backend ollama > "$run/$split.partial"
    mv "$run/$split.partial" "$run/$split.json"
    .venv/bin/python -c '
import json, sys
with open(sys.argv[1]) as source:
    report = json.load(source)
print(json.dumps({key: report[key] for key in ("split", "provider", "summary")}, indent=2))
' "$run/$split.json"
done
