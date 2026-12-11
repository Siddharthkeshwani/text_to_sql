begin;

-- Existing workspace profiles are retained. Enroll future users explicitly.
drop trigger if exists askdb_new_user on auth.users;
drop function if exists public.askdb_create_profile();

drop policy if exists runs_insert on public.query_runs;
drop policy if exists runs_update on public.query_runs;
revoke all on public.profiles, public.query_runs, public.rate_limits, public.audit_log
from public, anon, authenticated;
grant select on public.profiles, public.query_runs to authenticated;

revoke all on public.audit_log from service_role;
grant select, insert on public.audit_log to service_role;

notify pgrst, 'reload schema';
commit;
