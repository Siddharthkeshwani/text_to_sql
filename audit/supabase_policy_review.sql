-- Read-only dashboard review. Output contains policy metadata and profile counts.
begin read only;

select schemaname, tablename, rowsecurity
from pg_tables
where schemaname in ('public', 'demo', 'storage')
order by 1, 2;

select schemaname, tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies
where schemaname in ('public', 'demo', 'storage')
order by 1, 2, 3;

select ns.nspname as schema_name, cls.relname as relation, cls.relkind,
       coalesce(cls.reloptions, '{}'::text[]) as options
from pg_class cls join pg_namespace ns on ns.oid = cls.relnamespace
where ns.nspname in ('public', 'demo', 'storage') and cls.relkind in ('v', 'm')
order by 1, 2;

select grantee, table_schema, table_name, privilege_type
from information_schema.role_table_grants
where grantee in ('anon', 'authenticated', 'service_role', 'askdb_reader')
  and table_schema in ('public', 'demo', 'storage')
order by 1, 2, 3, 4;

select role.rolname, ns.nspname as schema_name, cls.relname as relation,
       case when cls.relkind = 'S' then 'sequence' else 'relation' end as object_type,
       checks.privilege
from pg_class cls join pg_namespace ns on ns.oid = cls.relnamespace
cross join pg_roles role
cross join lateral (
    select privilege
    from unnest(case when cls.relkind = 'S' then array['USAGE', 'SELECT', 'UPDATE']
                    else array['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER']
               end) as privileges(privilege)
    where case when cls.relkind = 'S' then has_sequence_privilege(role.oid, cls.oid, privilege)
               else has_table_privilege(role.oid, cls.oid, privilege) end
) checks
where ns.nspname in ('public', 'demo', 'storage') and cls.relkind in ('r', 'p', 'v', 'm', 'f', 'S')
  and role.rolname in ('anon', 'authenticated', 'service_role', 'askdb_reader')
order by 1, 2, 3, 5;

select member.rolname as member, granted.rolname as granted_role, membership.admin_option
from pg_auth_members membership
join pg_roles member on member.oid = membership.member
join pg_roles granted on granted.oid = membership.roleid
where member.rolname in ('anon', 'authenticated', 'service_role', 'askdb_reader')
   or granted.rolname = 'askdb_reader'
order by 1, 2;

select ns.nspname as schema_name, proc.proname, pg_get_function_identity_arguments(proc.oid) as signature,
       pg_get_userbyid(proc.proowner) as owner, proc.prosecdef as security_definer, proc.proconfig,
       has_function_privilege('anon', proc.oid, 'EXECUTE') as anon_execute,
       has_function_privilege('authenticated', proc.oid, 'EXECUTE') as authenticated_execute,
       has_function_privilege('service_role', proc.oid, 'EXECUTE') as service_execute
from pg_proc proc join pg_namespace ns on ns.oid = proc.pronamespace
where ns.nspname in ('public', 'demo') and proc.proname not like 'pg_%'
order by 1, 2, 3;

select tgname, tgenabled
from pg_trigger where tgrelid = 'auth.users'::regclass and not tgisinternal;

select role, count(*) as profiles from public.profiles group by role order by role;
select extname, extversion from pg_extension order by extname;

rollback;
