# Contributing to Workspace Navigator

Thank you for your interest in improving **Workspace Navigator**! Every contribution—from bug reports and docs to cross-platform polish and UI features—is welcome.

## Local Development Setup

### 1. Backend (Python 3.8+, Zero Third-Party Runtime Dependencies)
```powershell
git clone https://github.com/Hiak-Harsha/Workspace-Navigator.git
cd Workspace-Navigator
python -m unittest discover -p "test_*.py" -v
```
Or with `pytest` installed:
```powershell
python -m pytest test_navigator.py -v
```

Start the local server:
```powershell
python server.py
```
The dashboard is served at `http://127.0.0.1:8585`.

### 2. Frontend (React + Vite + Tailwind CSS)
```powershell
cd frontend
npm install
npm run dev       # Hot-reload dev server
npm run build     # Rebuilds frontend/dist served by server.py
```

### 3. Optional Local AI (Ollama)
If you want to test AI-assisted categorization or semantic search:
```powershell
ollama pull llama3.2:latest
ollama serve
```

## Guidelines
- Keep the Python backend **zero-dependency** (stdlib only) so `setup.bat` / `server.py` works out of the box without virtualenvs.
- Never hardcode personal usernames or OS-specific paths—use `Path.home()`, `os.environ`, or `config_store.py`.
- Add or update unit/integration tests in `test_navigator.py` for any behavior change.
- Run `python -m compileall -q .` and `python -m unittest discover -p "test_*.py" -v` before opening a PR.
