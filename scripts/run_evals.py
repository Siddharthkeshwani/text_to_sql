"""Run the evaluation CLI from the repository root."""
from pathlib import Path
from runpy import run_path

if __name__ == "__main__":
    run_path(str(Path(__file__).resolve().parents[1] / "backend" / "evals" / "run_evals.py"), run_name="__main__")
