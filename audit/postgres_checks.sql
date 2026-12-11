-- Execute against the disposable fixture only.
begin;

do $permissions$
begin
    if exists (
        select 1 from pg_trigger
        where tgrelid = 'auth.users'::regclass and tgname = 'askdb_new_user' and tgenabled <> 'D'
    ) then raise exception 'Workspace enrollment must be explicit'; end if;

    if exists (
        select 1 from pg_tables
        where (schemaname = 'demo' or (
            schemaname = 'public' and tablename in ('profiles', 'query_runs', 'rate_limits', 'audit_log')
        )) and not rowsecurity
    ) then raise exception 'Expected workspace and demo tables to enforce RLS'; end if;

    if has_table_privilege('anon', 'public.query_runs', 'SELECT')
       or has_table_privilege('authenticated', 'public.query_runs', 'INSERT')
       or has_table_privilege('authenticated', 'public.query_runs', 'UPDATE')
       or has_table_privilege('authenticated', 'public.profiles', 'UPDATE')
       or has_table_privilege('service_role', 'public.audit_log', 'UPDATE')
       or has_table_privilege('service_role', 'public.audit_log', 'DELETE')
       or has_table_privilege('service_role', 'public.audit_log', 'TRUNCATE')
       or has_table_privilege('authenticated', 'demo.customers', 'SELECT')
    then raise exception 'Unexpected workspace privilege'; end if;

    if has_function_privilege('anon', 'public.run_readonly_query(text,integer,integer)', 'EXECUTE')
       or has_function_privilege('authenticated', 'public.run_readonly_query(text,integer,integer)', 'EXECUTE')
       or not has_function_privilege('service_role', 'public.run_readonly_query(text,integer,integer)', 'EXECUTE')
    then raise exception 'Unexpected sandbox RPC privilege'; end if;
end
$permissions$;

insert into auth.users (id,email,raw_user_meta_data)
values ('efd4c000-0000-4000-8000-000000000001','audit_a@example.test','{}'),
       ('efd4c000-0000-4000-8000-000000000002','audit_b@example.test','{}'),
       ('efd4c000-0000-4000-8000-000000000003','audit_admin@example.test','{}');

do $enrollment$
begin
    if exists (select 1 from public.profiles where email like 'audit_%@example.test')
    then raise exception 'Auth-only test accounts must not get workspace profiles'; end if;
end
$enrollment$;

insert into public.profiles (id, email, role)
select id, email, case when email = 'audit_admin@example.test' then 'admin' else 'analyst' end
from auth.users where email in ('audit_a@example.test','audit_b@example.test','audit_admin@example.test');

insert into public.query_runs (user_id, question, status)
values ('efd4c000-0000-4000-8000-000000000001','audit_a_query','pending_review'),
       ('efd4c000-0000-4000-8000-000000000002','audit_b_query','pending_review');

set local role authenticated;
select set_config('request.jwt.claim.sub','efd4c000-0000-4000-8000-000000000001',true);

do $owner$
begin
    if (select count(*) from public.query_runs) <> 1
       or (select count(*) from public.profiles) <> 1
       or not exists (select 1 from public.query_runs where question='audit_a_query')
    then raise exception 'Analyst visibility must be scoped to their profile and runs'; end if;
end
$owner$;

select set_config('request.jwt.claim.sub','efd4c000-0000-4000-8000-000000000003',true);

do $admin$
begin
    if (select count(*) from public.query_runs) <> 2
    then raise exception 'Explicit admin profile should be able to read the review queue'; end if;
end
$admin$;

reset role;
set local role service_role;

do $audit$
begin
    insert into public.audit_log (event, detail) values ('audit_fixture', '{}'::jsonb);
    if not exists (select 1 from public.audit_log where event='audit_fixture')
    then raise exception 'Backend must retain audit append and read privileges'; end if;
end
$audit$;

rollback;
select 'PASS explicit enrollment, RLS ownership, admin visibility, sandbox grants, append-only audit access' as result;
