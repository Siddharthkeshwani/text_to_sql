# AskDB audit checks

Run these commands from the repository root. The default runner uses synthetic accounts and stays local. Install the normal backend and frontend dependencies first.

```powershell
backend\.venv\Scripts\python.exe audit/run_all.py
backend\.venv\Scripts\python.exe audit/authz_matrix.py
backend\.venv\Scripts\python.exe audit/frontend_build.py --use-project-public-config
backend\.venv\Scripts\python.exe audit/secret_scan.py --bundle
backend\.venv\Scripts\python.exe audit/headers_cache_tests.py
```

- `run_all.py` runs the redacted Git scan, backend tests including a fixture smoke journey, the local authorization matrix, offline evals, frontend lint and build, and compiled bundle inspection.
- `authz_matrix.py` uses the existing mock project transport. It covers public and protected reads, cross-owner calls, role-gated listing, pagination limits and request models.
- `frontend_build.py` uses a synthetic publishable key by default. The project option reads the existing local **public** URL and anon key directly from the backend environment file. It never prints either value.
- `headers_cache_tests.py` makes ordinary GET requests on the known production origin or a specified localhost origin. A missing required header produces a nonzero exit.
- `e2e/anonymous_routes.cjs` serves the compiled frontend on a temporary localhost port with the proposed Vercel frontend headers. Install `playwright-core` in `.local/audit-browser`, then run `node audit/e2e/anonymous_routes.cjs`. Set `AUDIT_CHROME_EXECUTABLE` if Chrome is in a different location. The test blocks cross-origin requests.

### Database checks

For a **disposable local PostgreSQL cluster**, apply `audit/db_fixture.sql`, then `supabase/schema.sql`, then `audit/postgres_checks.sql` with `psql -v ON_ERROR_STOP=1`. The fixture creates roles and an Auth schema shim. Its checks use synthetic `audit_` users and roll back their writes. To verify an upgrade, install the old schema first, apply `supabase/security_hardening.sql` twice, then run the same checks.

For hosted metadata, paste [supabase_policy_review.sql](supabase_policy_review.sql) in the SQL Editor. The query set is read-only. Apply the migration only as described in the [deployment checklist](DEPLOY_CHECKLIST.md).

### Saved evidence

Raw local scan and test outputs live in `audit/scans/`, which Git and Vercel ignore. The source-level checks can be rerun without a Supabase user, cloud credential or model API key. The CI workflow separately checks npm and Python advisories.
