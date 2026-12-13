# Workspace Navigator

[![CI](https://github.com/Hiak-Harsha/Workspace-Navigator/actions/workflows/ci.yml/badge.svg)](https://github.com/Hiak-Harsha/Workspace-Navigator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Local AI: Ollama Optional](https://img.shields.io/badge/Local%20AI-Ollama%20(llama3.2)-black)](https://ollama.com/)

**Stop losing projects in `Desktop (2)` clones.** Workspace Navigator is a local-first **workspace dashboard, desktop auto-organizer, SHA-256 duplicate auditor, and optional Ollama AI sorter** backed by a zero-dependency Python HTTP server and a React + Tailwind dashboard.

---

## Why Workspace Navigator?

- **Zero-Dependency Python Backend:** Runs on pure Python 3.8+ standard library (`server.py`) with no mandatory pip packages.
- **React + Vite Dashboard (`http://127.0.0.1:8585`):** Bento overview, Command Palette (`Ctrl+K`), live file/folder Preview Drawer, and one-click launchers for **File Manager**, **VS Code**, and **Terminal**.
- **Token-Safe + Local AI Sorting:**
  - Deterministic word-boundary classification avoids false positives (e.g., `"ai"` inside `"mail"` or `"ml"` inside `"html"`) and waits `min_age_seconds` (default `20s`) before touching new downloads.
  - **Optional Ollama (`llama3.2:latest`)** integration ([`ollama_ai.py`](ollama_ai.py)) for dynamic folder sorting and semantic navigation—100% local, zero cloud calls.
- **SHA-256 Deduplication & Redundancy Engine:**
  - Checks content hashes and folder manifests before moving items so identical copies are recycled instead of creating `Folder (1)`, `Folder (2)` clutter.
  - Audits existing workspaces for exact duplicate files, numbered collision folders (`identical` / `subset` / `different`), empty directories, 0-byte files, and `~$` / `.tmp` artifacts—while skipping `.git`, `node_modules`, `.venv`, and `__pycache__`.
- **Nested Git Awareness:** Scans top-level and nested `.git` repositories (up to depth 2) with `.git/HEAD` / `.git/index` / `.git/config` `mtime` caching so unchanged repos skip `git` subprocess calls.
- **Persistent SQLite Incremental Index (`index_store.py`):** Zero-dependency SQLite WAL cache (`navigator_index.db`) storing partial/full SHA-256 hashes keyed by `(size, mtime_ns)`, Git status snapshots, and user classification corrections (`classification_feedback`)—making rescans near-instant across large workspaces.
- **Confidence-Scored Hybrid Classifier + Feedback Learning:** Combines user correction rules, weighted keyword tokens, depth-1 manifests (`package.json`, `pyproject.toml`, `requirements.txt`), and `README.md` ML hints. Teach custom placements directly from the Preview Drawer.
- **Scalable Semantic Search:** Pre-ranks all workspace items across `name`, `category`, Git branch/remote, and favorites before Ollama re-ranking (no 90-item catalog limit), with automatic lexical fallback when Ollama is offline.
- **Safe OS Trash / Recycle Bin:** Moves deleted items to the Windows Recycle Bin (`SHFileOperationW`), macOS Finder Trash, or Linux `gio trash` / `trash-put`, restricted strictly to managed Workspace/Desktop roots.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite Dashboard (frontend/dist)"] --> API["HTTP Server (server.py :8585)"]
    API --> IDX["SQLite Incremental Index (index_store.py)"]
    API --> CLF["Hybrid Classifier + Feedback (classifier.py)"]
    API --> RED["SHA-256 Deduplicator (redundancy.py)"]
    API --> GIT["Git mtime Inspector (git_inspector.py)"]
    API --> OLL["Lexical + Ollama AI (ollama_ai.py)"]
    RED --> IDX
    GIT --> IDX
    CLF --> IDX
```

---

## Key HTTP Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/projects` | Indexed Workspace/Desktop/extra-root items, Git attention summary, and stats |
| `GET` | `/api/preview?path=...` | Directory tree, `README.md` snippet, or file preview |
| `POST` | `/api/open` | Cross-platform launch in File Manager, VS Code, Terminal, or Default App |
| `POST` | `/api/classification-feedback` | Save a user category override into SQLite feedback memory |
| `GET` | `/api/index-stats` | Cached file hashes, Git repo count, learned rules count, and DB size |
| `GET` | `/api/duplicates` | Run/fetch SHA-256 duplicate, collision folder, and junk audit |
| `POST` | `/api/ai/smart-sort` & `/api/ai/search` | Local Ollama (`llama3.2`) dynamic sorting and semantic search |

---

## Quick Start

### Windows (One-Click)
1. Ensure **Python 3.8+** is installed (`python --version`).
2. Double-click **`setup.bat`** (or run `.\setup.ps1 -Launch` in PowerShell):
   - Auto-detects your active **Desktop** (including OneDrive-redirected Desktops via Windows Registry).
   - Initializes your **Workspace** categories (`00_Archives_Storage` through `06_Career_Personal`).
   - Writes `organizer_config.json` with Auto-Organizer **PAUSED** by default so nothing moves without your consent.
   - Opens the dashboard at `http://127.0.0.1:8585`.

### macOS / Linux / Manual Run
```bash
git clone https://github.com/Hiak-Harsha/Workspace-Navigator.git
cd Workspace-Navigator
cp organizer_config.example.json organizer_config.json   # optional customization
python server.py
```
Then open `http://127.0.0.1:8585`.

### Optional: Enable Local Ollama AI Sorting
```bash
ollama pull llama3.2:latest
ollama serve
```
Workspace Navigator automatically detects local Ollama at `http://127.0.0.1:11434` when running.

---

## CLI Usage & Safe Dry-Run

```powershell
# Initialize workspace folders & config on a new machine
python server.py --init

# Preview what Desktop organization would do (no files moved)
python server.py --migrate-dry-run

# Execute Desktop organization now
python server.py --migrate-execute

# Run redundant-file audit and print JSON report
python server.py --scan-duplicates
```

PowerShell helpers (Windows):
```powershell
.\migrate_desktop.ps1           # Dry-run
.\migrate_desktop.ps1 -Execute  # Move & deduplicate
.\rollback_desktop.ps1          # Restore moved items from migration_manifest.json
```

---

## Project Structure

```text
├── server.py                      # HTTP API, file launchers, safe OS trash, CLI
├── index_store.py                 # Persistent SQLite WAL cache (hashes, git, feedback)
├── navigator_core.py              # Core workspace orchestration & config facade
├── classifier.py                  # Token-safe deterministic file/folder rules
├── ollama_ai.py                   # Optional local Ollama (llama3.2) sorting & search
├── redundancy.py                  # SHA-256 duplicate & folder collision engine
├── git_inspector.py               # Parallel Git status & unpushed commit scanner
├── previewer.py                   # Directory & file preview payload builder
├── config_store.py                # Universal path detection & config persistence
├── organizer_config.example.json  # Clean starter config template
├── frontend/                      # React + Vite + Tailwind CSS dashboard
└── test_navigator.py              # Unit & end-to-end HTTP integration tests
```

---

## Contributing

Contributions, bug reports, and cross-platform improvements are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for local backend/frontend development instructions, and run tests before opening a PR:

```bash
python -m unittest discover -p "test_*.py" -v
```

## License

MIT License — see [LICENSE](LICENSE) for details.
