"""Scan Git blobs and build output without printing matched values."""
import argparse
import base64
import io
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "private_key": rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----",
    "groq_key": rb"\bgsk_[A-Za-z0-9]{20,}\b",
    "supabase_secret": rb"\bsb_secret_[A-Za-z0-9_-]{16,}\b",
    "github_token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,})\b",
    "openai_key": rb"\bsk-(?:proj-)?[A-Za-z0-9_-]{25,}\b",
    "aws_access_key": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "postgres_credentials": rb"postgres(?:ql)?://(?!user:pass@)[^/\s:\"'<>]+:[^@\s\"'<>]+@[^/\s\"'<>]+",
}
JWT = re.compile(rb"\beyJ[A-Za-z0-9_-]{9,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{15,}\b")
LOCAL_URL = re.compile(rb"(?:https?|wss?)://(?:localhost|127\.0\.0\.1)(?::\d+)?", re.IGNORECASE)


def git(*args, data=None) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=ROOT, input=data, check=True, stdout=subprocess.PIPE,
    ).stdout


def credential_hits(data: bytes, *, client_bundle=False) -> set[str]:
    hits = {name for name, rule in RULES.items() if re.search(rule, data)}
    for match in JWT.finditer(data):
        if client_bundle:
            part = match.group().split(b".")[1]
            try:
                claims = json.loads(base64.urlsafe_b64decode(part + b"=" * (-len(part) % 4)))
                if isinstance(claims, dict) and claims.get("role") == "anon":
                    continue
            except (ValueError, UnicodeError):
                hits.add("unclassified_bundle_jwt")
                continue
        hits.add("jwt")
    return hits


def private_path(path: Path) -> bool:
    return (
        path.name.startswith(".env") and not path.name.endswith(".example")
        or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db", ".dump", ".bak"}
        or path.name.lower() in {"credentials.json", "service-account.json", "id_rsa", "id_ed25519"}
        or any(part in {".venv", "node_modules", "dist", "__pycache__", ".vercel", ".terraform"} for part in path.parts)
    )


def worktree():
    hits = set()
    files = sorted(set(filter(None, git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0"))))
    for raw_name in files:
        name = raw_name.decode(errors="replace")
        path = ROOT / name
        if private_path(Path(name)):
            hits.add((name, "sensitive_path"))
        if path.is_file() and not path.is_symlink():
            hits.update((name, kind) for kind in credential_hits(path.read_bytes()))
    return len(files), hits


def history():
    revisions = git("rev-list", "--all").splitlines()
    paths = {}
    hits = set()
    for revision in revisions:
        for entry in git("ls-tree", "-rz", revision.decode()).split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            _, kind, oid = metadata.split()
            if kind != b"blob":
                continue
            name = raw_name.decode(errors="replace")
            paths.setdefault(oid, set()).add(name)
            if private_path(Path(name)):
                hits.add((name, "sensitive_path"))
    stream = io.BytesIO(git("cat-file", "--batch", data=b"\n".join(paths) + b"\n") if paths else b"")
    for oid in paths:
        header = stream.readline().split()
        if len(header) != 3 or header[0] != oid:
            raise ValueError("Unexpected Git object response")
        data = stream.read(int(header[2]))
        stream.read(1)
        hits.update((name, kind) for name in paths[oid] for kind in credential_hits(data))
    return len(revisions), len(paths), hits


def bundle():
    directory = ROOT / "frontend" / "dist"
    assets = [path for path in directory.rglob("*") if path.is_file() and not path.is_symlink()]
    if not assets:
        raise ValueError("Build the frontend before scanning the bundle")
    from dotenv import dotenv_values

    env_file = ROOT / "backend" / ".env"
    settings = dotenv_values(env_file) if env_file.is_file() else {}
    known = {name: settings.get(name) for name in ("SUPABASE_SERVICE_ROLE_KEY", "GROQ_API_KEY")}
    hits = set()
    observations = set()
    for path in assets:
        data = path.read_bytes()
        name = path.relative_to(directory).as_posix()
        hits.update((name, kind) for kind in credential_hits(data, client_bundle=True))
        hits.update((name, f"configured_{key.lower()}") for key, value in known.items() if value and value.encode() in data)
        for literal in set(LOCAL_URL.findall(data)):
            if name.startswith("assets/react-") and literal == b"http://localhost":
                observations.add((name, "React Router fallback parsing origin"))
            elif name.startswith("assets/supabase-") and literal == b"http://localhost:9999":
                observations.add((name, "Supabase Auth SDK default overridden by configured origin"))
            else:
                hits.add((name, "loopback_url"))
        if path.suffix == ".map":
            hits.add((name, "source_map"))
    return len(assets), hits, observations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", action="store_true", help="Also scan frontend/dist.")
    args = parser.parse_args()
    files, tree_hits = worktree()
    revisions, blobs, history_hits = history()
    checks = {
        "working_tree": {"files": files, "hits": sorted(tree_hits)},
        "history": {"commits": revisions, "blobs": blobs, "hits": sorted(history_hits)},
    }
    if args.bundle:
        assets, bundle_hits, observations = bundle()
        checks["bundle"] = {"files": assets, "hits": sorted(bundle_hits), "observations": sorted(observations)}
    print(json.dumps(checks, indent=2))
    return int(any(check["hits"] for check in checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())
