-- N35: Flighty-style Dynamic Island countdown. One row per live flight Live Activity (push token + what the
-- island shows). The live-activity-push Edge Function writes and reads it with the service role; no public access.
create table if not exists public.live_activity_pushes (
  token      text primary key,
  state      jsonb not null default '{}'::jsonb,
  depart_at  timestamptz,
  arrive_at  timestamptz,
  target_at  timestamptz not null,
  created_at timestamptz not null default now()
);
alter table public.live_activity_pushes enable row level security;
-- (no policies: only the Edge Function, with the service role, can touch it)

-- When the last tick ran: the function skips a tick that comes within 4 minutes of the last, so no secret is needed.
create table if not exists public.live_activity_ticks (
  id      int primary key,
  last_at timestamptz
);
alter table public.live_activity_ticks enable row level security;

-- Every 5 minutes: send each live flight its time left. Needs the pg_cron and pg_net extensions.
create extension if not exists pg_cron;
create extension if not exists pg_net;
select cron.schedule(
  'live-activity-push',
  '*/5 * * * *',
  $$
  select net.http_post(
    url := 'https://yfupehkygkkccybefuam.supabase.co/functions/v1/live-activity-push',
    headers := jsonb_build_object('Content-Type', 'application/json'),
    body := '{"action":"tick"}'::jsonb
  );
  $$
);
