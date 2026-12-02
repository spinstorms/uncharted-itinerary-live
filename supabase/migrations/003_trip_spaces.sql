-- StayOdds 1.2.0: sync between devices and shared trips.
-- A "space" is a small JSON document (trips, shortlist, plan) reached by a random code plus a secret key.
-- The table is closed to the public; the app only reaches it through the two functions below,
-- which check the key's hash. No accounts, no personal data beyond the trips themselves.

create table if not exists public.trip_spaces (
  code text primary key check (char_length(code) between 8 and 40),
  key_hash text not null,
  kind text not null default 'personal' check (kind in ('personal', 'trip')),
  data jsonb not null default '{}'::jsonb,
  version bigint not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.trip_spaces enable row level security;
revoke all on public.trip_spaces from anon, authenticated;

create or replace function public.space_get(p_code text, p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  r public.trip_spaces%rowtype;
begin
  select * into r from public.trip_spaces where code = p_code;
  if not found then
    return null;
  end if;
  if r.key_hash <> encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex') then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  return jsonb_build_object('data', r.data, 'version', r.version, 'updatedAt', r.updated_at, 'kind', r.kind);
end;
$$;

-- Creates the space on first write. With p_base_version set, refuses to overwrite a newer copy and returns it
-- instead ({conflict: true, ...}) so the app can merge and try again.
create or replace function public.space_put(p_code text, p_key text, p_kind text, p_data jsonb, p_base_version bigint)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  r public.trip_spaces%rowtype;
  h text := encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex');
begin
  if char_length(coalesce(p_key, '')) < 20 then
    raise exception 'key too short' using errcode = '22023';
  end if;
  if pg_column_size(p_data) > 400000 then
    raise exception 'too large' using errcode = '54000';
  end if;
  select * into r from public.trip_spaces where code = p_code for update;
  if not found then
    insert into public.trip_spaces (code, key_hash, kind, data)
    values (p_code, h, case when p_kind = 'trip' then 'trip' else 'personal' end, coalesce(p_data, '{}'::jsonb));
    return jsonb_build_object('version', 1, 'created', true);
  end if;
  if r.key_hash <> h then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  if p_base_version is not null and p_base_version <> r.version then
    return jsonb_build_object('conflict', true, 'data', r.data, 'version', r.version);
  end if;
  update public.trip_spaces
    set data = coalesce(p_data, '{}'::jsonb), version = r.version + 1, updated_at = now()
    where code = p_code;
  return jsonb_build_object('version', r.version + 1);
end;
$$;

revoke all on function public.space_get(text, text) from public;
revoke all on function public.space_put(text, text, text, jsonb, bigint) from public;
grant execute on function public.space_get(text, text) to anon, authenticated;
grant execute on function public.space_put(text, text, text, jsonb, bigint) to anon, authenticated;
