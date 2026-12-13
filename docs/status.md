# Day 1

Froze 15 synthetic cases and owner policy at 91c7166. Raw search splits whitespace.
QA and evaluation remove stop words. Both paired modes use QA preprocessing.
Run python -m local_knowledge_assistant.lexical /tmp/pair --time in the synced environment.
Recall@3 improved 6/10 to 10/10 but unsupported hits rose 0/5 to 4/5. Keep AND.
Local pytest passed 52 tests and both Ruff checks passed. No hosted run, inference
or held study. Historical v1 uses 181b32a. Next ingest exports in the gate.
