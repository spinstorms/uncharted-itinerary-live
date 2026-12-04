-- Dec 2026: Supabase free egress (5 GB) ran out because every data job downloaded every table again.
-- Each table now bumps a tiny "changed_at" row whenever it changes, so jobs can reuse their cached copy of
-- unchanged tables and only download the ones that really changed. Readable by anyone (it only holds times).
create table if not exists public.table_versions (
  table_name text primary key,
  changed_at timestamptz not null default now()
);
alter table public.table_versions enable row level security;
drop policy if exists "table_versions readable" on public.table_versions;
create policy "table_versions readable" on public.table_versions for select using (true);

create or replace function public.bump_table_version() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.table_versions (table_name, changed_at) values (TG_TABLE_NAME, now())
  on conflict (table_name) do update set changed_at = now();
  return null;
end $$;

do $$
declare t text;
begin
  foreach t in array array['properties','property_facts','first_hand_reviews','licensed_guest_scores',
                           'editorial_ratings','youtube_reviews','official_awards','booking_links']
  loop
    if to_regclass('public.' || t) is not null then
      execute format('drop trigger if exists bump_version on public.%I', t);
      execute format('create trigger bump_version after insert or update or delete or truncate on public.%I
                      for each statement execute function public.bump_table_version()', t);
      insert into public.table_versions (table_name) values (t) on conflict do nothing;
    end if;
  end loop;
end $$;
