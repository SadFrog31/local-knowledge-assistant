# Development environment

## Reported hardware and runtime
- Windows host with Ubuntu in WSL.
- Intel Core i5-10400F.
- 32 GB DDR4 RAM.
- NVIDIA RTX 3060; VRAM capacity has not been verified.
- Ollama installed on Windows; the reported model name is ambiguous and must be checked with ollama list.

## Get the repository

Run inside Ubuntu in WSL:

```bash
mkdir -p ~/projects
cd ~/projects
gh repo clone SadFrog31/local-knowledge-assistant
cd local-knowledge-assistant
```

Keep the working copy in Ubuntu's filesystem. Open this folder as the Codex working directory.

## Environment inspection for M0
Run these commands where the corresponding software is installed. Record versions and failures; do not assume these checks pass.

Ubuntu / WSL:

```bash
python3 --version
git --version
gh auth status
nvidia-smi
```

Windows PowerShell:

```powershell
ollama --version
ollama list
nvidia-smi
```

Verify WSL-to-Windows Ollama connectivity using the actual local network configuration. Do not expose Ollama publicly or disable network protections to make it work.

## Application commands
Not available yet. The implementation milestone must add and verify dependency installation, CLI execution, formatting/linting, and tests before documenting them here.

## Configuration and data
Use an explicit local model tag and endpoint. Local inputs, generated databases, model caches, and private traces must stay outside version control. Provide synthetic or public fixtures separately when implementation starts.
