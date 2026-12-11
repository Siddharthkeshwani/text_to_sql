"""Run local defensive checks. Provider credentials are unnecessary."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NPM = "npm.cmd" if os.name == "nt" else "npm"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-only", action="store_true", help="Skip frontend build/lint and bundle inspection.")
    parser.add_argument("--production-headers", action="store_true", help="Also check the known production origin.")
    args = parser.parse_args()
    checks = [
        ("secrets", [sys.executable, "audit/secret_scan.py"]),
        ("backend unit and fixture smoke", [
            sys.executable, "-m", "pytest", "-c", "backend/pytest.ini", "backend/tests", "-q",
        ]),
        ("API authorization and validation", [sys.executable, "audit/authz_matrix.py"]),
        ("offline evaluations", [sys.executable, "backend/evals/run_evals.py", "--offline"]),
    ]
    if not args.api_only:
        checks.extend([
            ("frontend lint", [NPM, "--prefix", "frontend", "run", "lint"]),
            ("frontend build guard", [sys.executable, "audit/frontend_build.py"]),
            ("frontend bundle", [sys.executable, "audit/secret_scan.py", "--bundle"]),
        ])
    if args.production_headers:
        checks.append(("production headers", [sys.executable, "audit/headers_cache_tests.py"]))

    failures = []
    for name, command in checks:
        print(f"== {name} ==", flush=True)
        exit_code = subprocess.run(command, cwd=ROOT, check=False).returncode
        print(f"{'PASS' if exit_code == 0 else 'FAIL'} {name}", flush=True)
        if exit_code:
            failures.append(name)
    print(f"{len(checks) - len(failures)}/{len(checks)} check groups passed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
