# Portability and reading room evaluation

Direct loopback HTTP is the default. Set `LKA_OLLAMA_TRANSPORT=wsl`
for Windows curl. Index results count skips by reason. Relative paths
are opt-in with `--show-skips`.

The fresh synthetic suite was frozen at 1ecf448. AND found 6/12
and OR found 11/12 in the top three. Unsupported hits rose from
0/6 to 4/6, so keep AND. The custom gate blocked the exported pair.
Neither local transport reached a usable Ollama instance here.
No new embedding or answer measurements.

Local `bash verify.sh` passed 64 tests, both Ruff checks, the original
4e36963 exporter replay and the new report comparison. At that point, hosted CI and
live model verification were outstanding. Use a full checkout.

The project page now starts with the recorded cache citation. The
[usage guide](usage.md) keeps the detailed examples. The earlier Phase 2
workflow subsequently passed on GitHub. Phase 3 local verification
reproduced the lines 3–5 search hit and passed 64 tests.
