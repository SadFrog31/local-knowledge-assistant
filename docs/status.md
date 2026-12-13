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
4e36963 exporter replay and the new report comparison. Hosted CI and
live model verification remain outstanding. Use a full checkout.
