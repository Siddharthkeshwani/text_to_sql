-- Local disposable PostgreSQL only. Supplies the Supabase-facing role and auth schema shape.
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create table auth.users (id uuid primary key, email text, raw_user_meta_data jsonb);
create function auth.uid() returns uuid language sql stable set search_path = pg_catalog
as $function$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $function$;
grant usage on schema auth to authenticated;
