do $setup$
begin
    if not exists (select from pg_roles where rolname = 'askdb_reader') then
        create role askdb_reader nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
    end if;
    execute format('grant askdb_reader to %I', current_user);
end
$setup$;

revoke all on schema demo from public, anon, authenticated, service_role;
revoke all on all tables in schema demo from public, anon, authenticated, service_role, askdb_reader;
grant usage on schema demo to askdb_reader;
grant select on demo.categories, demo.products, demo.customers, demo.orders,
    demo.order_items, demo.support_tickets to askdb_reader;

do $rls$
declare relation text;
begin
    foreach relation in array array['categories','products','customers','orders','order_items','support_tickets'] loop
        execute format('alter table demo.%I enable row level security', relation);
        execute format('drop policy if exists sandbox_select on demo.%I', relation);
        execute format('create policy sandbox_select on demo.%I for select to askdb_reader using (true)', relation);
    end loop;
end
$rls$;

alter table public.profiles enable row level security;
alter table public.query_runs enable row level security;
alter table public.rate_limits enable row level security;
alter table public.audit_log enable row level security;

create or replace function public.askdb_is_admin() returns boolean
language sql stable security definer set search_path = pg_catalog
as $fn$ select exists (select 1 from public.profiles where id = auth.uid() and role = 'admin') $fn$;

drop policy if exists profiles_read on public.profiles;
create policy profiles_read on public.profiles for select to authenticated
using (id = (select auth.uid()) or (select public.askdb_is_admin()));

drop policy if exists runs_read on public.query_runs;
create policy runs_read on public.query_runs for select to authenticated
using (user_id = (select auth.uid()) or (select public.askdb_is_admin()));

drop policy if exists runs_insert on public.query_runs;
create policy runs_insert on public.query_runs for insert to authenticated
with check (user_id = (select auth.uid()));
drop policy if exists runs_update on public.query_runs;
create policy runs_update on public.query_runs for update to authenticated
using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

revoke all on public.profiles, public.query_runs, public.rate_limits, public.audit_log
from public, anon, authenticated, askdb_reader;
grant select on public.profiles, public.query_runs to authenticated;
-- Writes go through the API so browser credentials cannot change approval state.
grant select, insert, update, delete on public.profiles, public.query_runs,
    public.rate_limits, public.audit_log to service_role;

create or replace function public.run_readonly_query(
    p_sql text, p_max_rows int default 200, p_timeout_ms int default 3000
) returns jsonb
language plpgsql stable security definer
set search_path = pg_catalog, demo, pg_temp
set statement_timeout = '3000ms'
as $fn$
declare result jsonb;
begin
    if p_sql is null or length(p_sql) > 12000 or p_sql ~ ';|--|/\*|\$\$'
       or p_sql !~* '^\s*(select|with)\y' then
        raise exception 'Invalid sandbox statement' using errcode = '22023';
    end if;
    if p_max_rows is null or p_max_rows not between 1 and 200 or p_timeout_ms is distinct from 3000 then
        raise exception 'Invalid sandbox limits' using errcode = '22023';
    end if;
    execute format(
        'select jsonb_build_object(''rows'', coalesce(jsonb_agg(to_jsonb(t) - ''__askdb_row'' order by __askdb_row) filter (where __askdb_row <= $2), ''[]''::jsonb), ''truncated'', count(*) > $2)
         from (select q.*, row_number() over () as __askdb_row from (%s) q limit $1) t',
        p_sql
    ) into result using p_max_rows + 1, p_max_rows;
    return result;
end
$fn$;

create or replace function demo.askdb_explain_impl(p_sql text) returns jsonb
language plpgsql volatile security invoker
set search_path = pg_catalog, demo, pg_temp
as $fn$
declare plan jsonb;
begin
    if p_sql is null or length(p_sql) > 12000 or p_sql ~ ';|--|/\*|\$\$'
       or p_sql !~* '^\s*(select|with)\y' then
        raise exception 'Invalid sandbox statement' using errcode = '22023';
    end if;
    execute format('explain (format json) select * from (%s) q', p_sql) into plan;
    return jsonb_build_object(
        'total_cost', plan #> '{0,Plan,Total Cost}',
        'plan_rows', plan #> '{0,Plan,Plan Rows}'
    );
end
$fn$;

revoke all on function demo.askdb_explain_impl(text) from public, anon, authenticated, service_role;
grant execute on function demo.askdb_explain_impl(text) to askdb_reader;

create or replace function public.explain_readonly(p_sql text) returns jsonb
language sql stable security definer
set search_path = pg_catalog, demo, pg_temp
set statement_timeout = '3000ms'
as $fn$
    select demo.askdb_explain_impl(p_sql)
$fn$;

create or replace function public.demo_table_count() returns int
language sql stable security definer
set search_path = pg_catalog, demo, pg_temp
set statement_timeout = '3000ms'
as $fn$
    select count(*)::int from pg_tables
    where schemaname = 'demo'
      and tablename in ('categories','products','customers','orders','order_items','support_tickets')
$fn$;

grant usage, create on schema public to askdb_reader;
alter function public.run_readonly_query(text, int, int) owner to askdb_reader;
alter function public.explain_readonly(text) owner to askdb_reader;
alter function public.demo_table_count() owner to askdb_reader;
revoke create on schema public from askdb_reader;

create or replace function public.rate_limit_hit(p_key text, p_window_seconds int, p_max int)
returns table(allowed boolean, remaining int, retry_after_seconds int)
language plpgsql security definer
set search_path = pg_catalog
as $fn$
declare
    start_time timestamptz;
    hit_count int;
    seconds_left int;
begin
    if p_key is null or length(p_key) not between 1 and 150
       or p_window_seconds is null or p_window_seconds not between 1 and 86400
       or p_max is null or p_max not between 1 and 10000 then
        raise exception 'Invalid rate limit' using errcode = '22023';
    end if;
    insert into public.rate_limits as rl(key, window_start, count)
    values (p_key, date_bin(make_interval(secs => p_window_seconds), statement_timestamp(),
            '2000-01-01 00:00:00+00'::timestamptz), 1)
    on conflict (key) do update set
        window_start = greatest(excluded.window_start, rl.window_start),
        count = case when excluded.window_start > rl.window_start then 1
                     else least(rl.count + 1, p_max + 1) end
    returning rl.window_start, rl.count into start_time, hit_count;
    seconds_left := greatest(1, ceil(extract(epoch from
        start_time + make_interval(secs => p_window_seconds) - clock_timestamp()))::int);
    return query select hit_count <= p_max, greatest(0, p_max - hit_count), seconds_left;
end
$fn$;

revoke all on function public.askdb_touch(), public.askdb_touch_run(), public.askdb_create_profile(),
    public.askdb_audit_run(), public.askdb_is_admin()
from public, anon, authenticated;
grant execute on function public.askdb_is_admin() to authenticated;

revoke all on function public.run_readonly_query(text,int,int), public.explain_readonly(text),
    public.demo_table_count(), public.rate_limit_hit(text,int,int) from public, anon, authenticated;
grant execute on function public.run_readonly_query(text,int,int), public.explain_readonly(text),
    public.demo_table_count(), public.rate_limit_hit(text,int,int) to service_role;

notify pgrst, 'reload schema';
