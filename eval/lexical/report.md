# Development result · BLOCK

[AND](results/AND.json) → [OR](results/OR.json) on the [frozen protocol](protocol.md)
at 91c7166. Recall@3 rose from 6/10 to 10/10 and MRR@10 from 0.60
to 1.00. All six existing hits stayed first. Class, capacity, restore and format
went from missing to first. No losses. Of five unsupported questions, four
gained passages (0/5 → 4/5). Unrelated stayed empty. No model was called.

| Unsupported ID | First OR result | Missing evidence |
|---|---|---|
| encryption | notes.md:1-1 | persistence says nothing about encryption |
| interval | store.py:4-8 | refresh_index gives no schedule |
| permission | operations.md:10-11 | CSV gives no authorization rule |
| region | operations.md:7-9 | restore instructions omit backup location |

Keep AND. These matches could prompt unnecessary generation. Actual
abstention, answer correctness and generalization remain unmeasured.
Local medians were 277 µs AND and 321 µs OR (300 samples each,
Python 3.12.3, warm temporary SQLite index, shared sandbox). This small
timing sample is descriptive only. Reproduce with the export command
in the README plus `--time`.
