-- For an empty, dedicated Supabase project only. Never run against the live legacy table.
-- The Streamlit server must use a backend-only Supabase secret with access to this table.
create table public.devices (
  user_id text primary key,
  username text not null,
  history jsonb not null default '[]'::jsonb,
  favourites jsonb not null default '[]'::jsonb,
  streak_count integer not null default 0,
  last_active text not null default ''
);
alter table public.devices enable row level security;
revoke all on table public.devices from anon, authenticated;
grant select, insert, update on table public.devices to service_role;
