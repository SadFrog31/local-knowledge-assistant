# Local security review

Scope covers repository inspection, synthetic offline tests and one local answer smoke test. This review assumes a trusted machine, Git configuration, application checkout and Windows Ollama service. It does not certify the host, dependencies or model binaries.

## Local storage

**Finding** — With the observed default shell settings, the existing database and a fresh demo database had mode 0644 inside a 0755 directory. Other local users with access through ancestor directories could read the index. SQLite stores full text, paths and revision metadata. No other user's access was tested.

Run `umask 077` before indexing in each new shell, in a trusted Linux filesystem directory. The private setup test verified 0700 on the newly created index directory and 0600 on its database. This is a shell precaution. The application still inherits the caller's permissions. It does not encrypt data or tighten existing files.

Inspect an existing default database with `stat -c '%a %n' indexes indexes/lka.sqlite`. For a personally owned, unshared index, close active writers and use `chmod 700 indexes` and `chmod 600 indexes/lka.sqlite` if needed. Review any journal, WAL, shared-memory files, backups and custom database locations too. Avoid shared or untrusted database paths. Ignore rules cover common SQLite files and sidecars but do not protect files already tracked or prevent local reads.

## Input and output boundaries

| Area | Checked behavior | Remaining risk |
| --- | --- | --- |
| Corpus | Skips child symlinks, hidden paths, selected generated directories, secret-like names and unsupported or binary files. Rejects root symlinks. | Ordinary filenames may contain secrets. Git-ignored documents can be indexed. Review the root, avoid concurrent changes and use small inputs because files are read in memory. |
| Inference | Direct loopback HTTP with bounded reads, or explicit Windows curl with proxies and configuration disabled. No redirect following. Local GGUF metadata checked. Embedding digest pinned. | Chat uses a mutable tag. Local service configuration, model replacement and provider-side retention are outside the CLI's control. |
| Model output | Only a supplied source label and complete contiguous lines are accepted. Invalid choices fail closed. | A valid selection may repeat an injected instruction. Treat output as untrusted text and never execute it automatically. |
| Privacy | No default application prompt logs. Failure traces use fixed error codes. | Search arguments can enter history and process listings. Use stdin for ask. Terminal output, saved JSON and indexes can contain source data. |
| Evaluation | Synthetic files, pinned checksums, isolated temporary databases and split validation. | Checksums detect drift against a trusted freeze. They do not authenticate a modified checkout. |

Run `uv run pytest -q` for offline regression checks. Tests cover symlinks, exclusions, injection with a fabricated citation, remote model rejection, malformed responses, embedding transport failure and restricted index creation. No external vulnerability scan or dependency advisory audit was performed.

## Application boundary

The [API](api.md) is intended for a trusted local user. Compose binds to
IPv4 loopback on a Linux host network. There is no authentication.
Keep the index private and the service off shared interfaces. Requests
cannot select files or an upstream URL. The service validates citation
ranges before streaming text. This does not detect every misleading
source passage or injected instruction. See [the adversarial cases](../tests/test_api.py).
