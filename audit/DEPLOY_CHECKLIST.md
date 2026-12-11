# AskDB security deployment checklist

- Run the [local audit](README.md) and the CI gate. Resolve advisory failures or record an exception with an owner and expiry.
- For an existing Supabase project, paste [security_hardening.sql](../supabase/security_hardening.sql) in the SQL Editor, then run [supabase_policy_review.sql](supabase_policy_review.sql) and review the output privately. For a fresh installation, use the generated [schema.sql](../supabase/schema.sql) first.
- Review existing workspace profiles against your intended access list. Enroll future accounts explicitly using the [Supabase setup runbook](../README.md#1-supabase-setup).
- In Supabase Auth, disable public and anonymous sign-ups for this invite-only app. Confirm Site URL, permitted redirects, email controls, and admin MFA policy. Keep the demo schema outside the exposed API schemas.
- Use separate Supabase and model credentials for development, preview, and production. Scope the service-role and Groq keys to the backend deployment. The frontend build accepts a Supabase publishable key or a legacy anon key.
- Deploy the Vercel project from the repository root. Confirm the production login page, client assets, and the three API health routes load. Run the [read-only header check](headers_cache_tests.py) against the production origin after the release.
- With authorized disposable accounts in a test project, verify sign-in, analyst isolation, admin approval, and ordinary query execution. Confirm Supabase backups can be restored into a separate environment.
- Redeploy after environment changes. Retain the previous Vercel production deployment for rollback and record the tested commit and deployment URL.
