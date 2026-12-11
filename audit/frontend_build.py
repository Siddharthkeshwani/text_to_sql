"""Check the production build's public configuration boundary."""
import argparse
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
NPM = "npm.cmd" if os.name == "nt" else "npm"
DEMO_KEY = "sb_publishable_" + "audit_fixture_only"


def build(url: str, key: str):
    return subprocess.run(
        [NPM, "run", "build"], cwd=FRONTEND,
        env={**os.environ, "VITE_SUPABASE_URL": url, "VITE_SUPABASE_ANON_KEY": key},
        capture_output=True, text=True, check=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--use-project-public-config", action="store_true")
    args = parser.parse_args()
    url, key = "https://audit-fixture.example", DEMO_KEY
    if args.use_project_public_config:
        from dotenv import dotenv_values
        config = dotenv_values(ROOT / "backend" / ".env")
        url, key = config.get("SUPABASE_URL"), config.get("SUPABASE_ANON_KEY")
        if not url or not key:
            print("FAIL project public Supabase configuration is incomplete")
            return 1

    nonpublic_fixture = "audit-fixture.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.invalid-signature"
    refused = build("https://audit-fixture.example", nonpublic_fixture)
    blocked = refused.returncode != 0 and "VITE_SUPABASE_ANON_KEY must be" in refused.stderr
    print(f"{'PASS' if blocked else 'FAIL'} build refuses a synthetic non-anon key")

    result = build(url, key)
    if result.returncode != 0:
        print("FAIL public-config typecheck/build")
    else:
        print("PASS public-config typecheck/build")
    for line in result.stdout.splitlines():
        if line.startswith(("dist/", "✓ built")):
            print(line)
    return int(not blocked or result.returncode != 0)


if __name__ == "__main__":
    raise SystemExit(main())
