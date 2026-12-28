"""Root package proxy so `uvicorn app.main:app` works directly from the repository root (e.g. on Render)."""
from pathlib import Path

__path__ = [str(Path(__file__).resolve().parent.parent / "backend" / "app")]
