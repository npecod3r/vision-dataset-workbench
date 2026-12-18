# Vision Dataset Workbench (demo)

A small, self-contained image dataset review API. This is a new demonstration project, not a claim of prior professional work.

## Features
- Create datasets and register image metadata
- Filter images by label status, tags, and dimensions
- Save bounding box and polygon annotations with geometry validation
- SQLite persistence and a simple JSON API

## Run
Requires Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs.
