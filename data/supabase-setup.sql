-- Gridiron Zone pick'em: run once in Supabase (SQL Editor > New query > paste > Run).

-- Public profile: leaderboard name + newsletter consent (email stays in Supabase Auth, never public).
create table if not exists public.profiles (
  id uuid primary key references auth.users on delete cascade,
  username text not null unique check (char_length(username) between 3 and 20),
  newsletter boolean not null default false,
  created_at timestamptz not null default now()
);

-- One row per user per game.
create table if not exists public.picks (
  user_id uuid not null references auth.users on delete cascade,
  game_id text not null,
  week int not null,
  winner text not null,
  away_score int check (away_score between 0 and 99),
  home_score int check (home_score between 0 and 99),
  updated_at timestamptz not null default now(),
  primary key (user_id, game_id)
);

alter table public.profiles enable row level security;
alter table public.picks enable row level security;

-- Anyone can read leaderboard names; each user can only write their own profile.
drop policy if exists "profiles readable" on public.profiles;
create policy "profiles readable" on public.profiles for select using (true);
drop policy if exists "own profile insert" on public.profiles;
create policy "own profile insert" on public.profiles for insert with check (auth.uid() = id);
drop policy if exists "own profile update" on public.profiles;
create policy "own profile update" on public.profiles for update using (auth.uid() = id);

-- Each user can only read and write their own picks.
drop policy if exists "own picks read" on public.picks;
create policy "own picks read" on public.picks for select using (auth.uid() = user_id);
drop policy if exists "own picks insert" on public.picks;
create policy "own picks insert" on public.picks for insert with check (auth.uid() = user_id);
drop policy if exists "own picks update" on public.picks;
create policy "own picks update" on public.picks for update using (auth.uid() = user_id);
