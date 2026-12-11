"""Check ordinary AskDB routes for cache and security headers."""
import argparse
import json
import re
from urllib.parse import urlsplit

import httpx

PRODUCTION = "https://texttosql-six.vercel.app"
HTML = ("/", "/login", "/history", "/schema", "/review")
API = ("/api/health", "/api/health/config", "/api/health/db")
HEADERS = (
    "content-type", "content-security-policy", "x-content-type-options", "x-frame-options",
    "referrer-policy", "strict-transport-security", "permissions-policy",
    "cache-control", "vary", "access-control-allow-origin", "x-request-id",
)


def scope_url(raw: str) -> str:
    origin = raw.rstrip("/")
    parsed = urlsplit(origin)
    if origin == PRODUCTION:
        return origin
    if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"} and not (
        parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
    ):
        return origin
    raise ValueError("Use the AskDB production origin or a localhost origin.")


def check(base: str, api_only: bool) -> tuple[dict, bool]:
    results = {}
    with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
        for path in (*(() if api_only else HTML), *API):
            try:
                response = client.get(base + path)
                headers = {name: response.headers[name] for name in HEADERS if name in response.headers}
                passes = {"status_200": response.status_code == 200}
                if path in API:
                    passes["json"] = headers.get("content-type", "").startswith("application/json")
                    passes["cache_no_store"] = "no-store" in headers.get("cache-control", "").lower()
                    passes["nosniff"] = headers.get("x-content-type-options") == "nosniff"
                    passes["request_id"] = bool(re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", headers.get("x-request-id", "")))
                else:
                    csp = headers.get("content-security-policy", "")
                    passes["html"] = headers.get("content-type", "").startswith("text/html")
                    passes["content_security_policy"] = "script-src " in csp and "'unsafe-eval'" not in csp
                    passes["frame_defense"] = "frame-ancestors 'none'" in csp
                    passes["nosniff"] = headers.get("x-content-type-options") == "nosniff"
                results[path] = {"status": response.status_code, "headers": headers, "checks": passes}
            except httpx.HTTPError as error:
                results[path] = {"error": type(error).__name__, "checks": {"reachable": False}}
    return results, all(all(row["checks"].values()) for row in results.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=PRODUCTION)
    parser.add_argument("--api-only", action="store_true")
    args = parser.parse_args()
    try:
        origin = scope_url(args.base_url)
    except ValueError as error:
        parser.error(str(error))
    results, passed = check(origin, args.api_only)
    print(json.dumps({"origin": origin, "results": results}, indent=2))
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
