"""Exercise ordinary AskDB API authorization contracts using the local app fixture."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-c", "backend/pytest.ini", "audit/test_contracts.py",
         "-v", "--tb=short"],
        cwd=ROOT, check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
