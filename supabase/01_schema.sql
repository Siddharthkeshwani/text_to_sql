create schema if not exists demo;

create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    email text not null,
    full_name text,
    role text not null default 'analyst' check (role in ('analyst', 'admin')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.query_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.profiles(id) on delete cascade,
    question text not null,
    status text not null check (status in ('blocked','pending_review','needs_admin_approval','approved','rejected','executed','failed')),
    generated_sql text,
    final_sql text,
    edited boolean not null default false,
    explanation text,
    model_used text,
    source text not null default 'llm' check (source in ('llm','example_library')),
    fallback_chain jsonb not null default '[]',
    pipeline jsonb not null default '[]',
    validation jsonb,
    risk_level text check (risk_level in ('low','medium','high')),
    risk_reasons text[] not null default '{}',
    reviewer_verdict jsonb,
    confidence numeric check (confidence between 0 and 1),
    block_code text,
    approved_by uuid references public.profiles(id) on delete set null,
    approved_at timestamptz,
    review_note text,
    row_count int check (row_count >= 0),
    exec_ms int check (exec_ms >= 0),
    error_code text,
    last_actor uuid,
    request_id text,
    revision integer not null default 0,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists profiles_email_idx on public.profiles(email);
create index if not exists query_runs_owner_idx on public.query_runs(user_id, created_at desc);
create index if not exists query_runs_created_idx on public.query_runs(created_at desc);
create index if not exists query_runs_status_idx on public.query_runs(status, created_at desc);
create index if not exists query_runs_risk_idx on public.query_runs(risk_level);
create index if not exists query_runs_approved_by_idx on public.query_runs(approved_by);
create index if not exists query_runs_question_idx on public.query_runs(lower(question));

create table if not exists public.rate_limits (
    key text primary key,
    window_start timestamptz not null,
    count int not null check (count >= 1)
);

create table if not exists public.audit_log (
    id uuid primary key default gen_random_uuid(),
    user_id uuid,
    event text not null,
    detail jsonb not null default '{}',
    request_id text,
    created_at timestamptz not null default now()
);
create index if not exists audit_log_user_idx on public.audit_log(user_id, created_at desc);

create table if not exists demo.categories (
    id int primary key, name text not null unique,
    parent_id int references demo.categories(id) on delete set null
);
create table if not exists demo.products (
    id int primary key, sku text not null unique, name text not null,
    category_id int not null references demo.categories(id) on delete restrict,
    unit_price numeric(10,2) not null check (unit_price >= 0),
    unit_cost numeric(10,2) not null check (unit_cost >= 0),
    stock_qty int not null check (stock_qty >= 0),
    is_active boolean not null, created_at date not null
);
create table if not exists demo.customers (
    id int primary key, full_name text not null, email text not null, phone text not null,
    country text not null, city text not null,
    segment text not null check (segment in ('consumer','small_business','enterprise')),
    signup_date date not null
);
create table if not exists demo.orders (
    id int primary key, customer_id int not null references demo.customers(id) on delete restrict,
    order_date date not null,
    status text not null check (status in ('pending','paid','shipped','delivered','cancelled','returned')),
    channel text not null check (channel in ('web','mobile_app','marketplace')),
    shipping_country text not null,
    discount_pct numeric(5,2) not null check (discount_pct between 0 and 100)
);
create table if not exists demo.order_items (
    id int primary key, order_id int not null references demo.orders(id) on delete cascade,
    product_id int not null references demo.products(id) on delete restrict,
    quantity int not null check (quantity > 0),
    unit_price numeric(10,2) not null check (unit_price >= 0)
);
create table if not exists demo.support_tickets (
    id int primary key, customer_id int not null references demo.customers(id) on delete restrict,
    order_id int references demo.orders(id) on delete set null,
    priority text not null check (priority in ('low','medium','high','urgent')),
    status text not null check (status in ('open','in_progress','resolved','closed')),
    created_at date not null, resolved_at date check (resolved_at >= created_at)
);
create index if not exists categories_parent_idx on demo.categories(parent_id);
create index if not exists products_category_idx on demo.products(category_id);
create index if not exists customers_country_idx on demo.customers(country);
create index if not exists orders_customer_idx on demo.orders(customer_id);
create index if not exists orders_date_idx on demo.orders(order_date);
create index if not exists orders_status_idx on demo.orders(status);
create index if not exists items_order_idx on demo.order_items(order_id);
create index if not exists items_product_idx on demo.order_items(product_id);
create index if not exists tickets_customer_idx on demo.support_tickets(customer_id);
create index if not exists tickets_order_idx on demo.support_tickets(order_id);
create index if not exists tickets_status_idx on demo.support_tickets(status);

create or replace function public.askdb_touch() returns trigger
language plpgsql set search_path = pg_catalog as $fn$
begin
    new.updated_at := clock_timestamp();
    return new;
end
$fn$;
drop trigger if exists profiles_touch on public.profiles;
create trigger profiles_touch before update on public.profiles
for each row execute function public.askdb_touch();

create or replace function public.askdb_touch_run() returns trigger
language plpgsql set search_path = pg_catalog as $fn$
begin
    new.updated_at := clock_timestamp();
    new.revision := old.revision + 1;
    return new;
end
$fn$;
drop trigger if exists query_runs_touch on public.query_runs;
create trigger query_runs_touch before update on public.query_runs
for each row execute function public.askdb_touch_run();

create or replace function public.askdb_create_profile() returns trigger
language plpgsql security definer set search_path = pg_catalog as $fn$
begin
    insert into public.profiles(id, email, full_name)
    values (new.id, coalesce(new.email, ''), new.raw_user_meta_data->>'full_name')
    on conflict (id) do nothing;
    return new;
end
$fn$;
drop trigger if exists askdb_new_user on auth.users;
create trigger askdb_new_user after insert on auth.users
for each row execute function public.askdb_create_profile();

insert into public.profiles(id, email, full_name)
select id, coalesce(email, ''), raw_user_meta_data->>'full_name' from auth.users
on conflict (id) do nothing;

-- Promote one existing user in the SQL Editor.
-- update public.profiles set role = 'admin' where email = '<ADMIN_EMAIL>';

create or replace function public.askdb_audit_run() returns trigger
language plpgsql security definer set search_path = pg_catalog as $fn$
declare tag text;
begin
    tag := case
        when new.block_code = 'prompt_injection_suspected' then 'prompt_injection_blocked'
        when new.block_code = 'sql_blocked' then 'sql_blocked'
        when new.block_code = 'llm_refused' then 'llm_refused'
        else new.status
    end;
    insert into public.audit_log(user_id, event, detail, request_id)
    values (coalesce(new.last_actor, new.user_id), tag,
            jsonb_strip_nulls(jsonb_build_object(
                'query_id', new.id, 'status', new.status, 'risk_level', new.risk_level,
                'block_code', new.block_code, 'error_code', new.error_code,
                'row_count', new.row_count, 'exec_ms', new.exec_ms
            )), new.request_id);
    return new;
end
$fn$;
drop trigger if exists query_runs_audit on public.query_runs;
create trigger query_runs_audit after insert or update on public.query_runs
for each row execute function public.askdb_audit_run();
