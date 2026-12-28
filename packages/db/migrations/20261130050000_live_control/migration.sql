alter table live.feed add column election text;--> statement-breakpoint
update live.feed set election = case when id like 'es.interior_live.2026-11-29%' then 'es/2026-11-29-general' when id like 'us.%' then 'us/2026-11-03-general' end;--> statement-breakpoint
alter table live.call add column by text;--> statement-breakpoint
create table live.hold (
  kind text not null check (kind in ('polling', 'projecting')),
  scope text not null check (scope in ('all', 'election', 'feed')),
  target text not null default '',
  by text not null,
  note text,
  since timestamptz not null default now(),
  primary key (kind, scope, target),
  check ((scope = 'all') = (target = '')),
  check (kind = 'polling' or scope = 'election')
);--> statement-breakpoint
insert into live.hold (kind, scope, target, by, note)
values ('projecting', 'election', 'us/2026-11-03-general', 'setup', 'Automatic projections start paused.');--> statement-breakpoint
create table live.log (
  id bigint generated always as identity primary key,
  at timestamptz not null default now(),
  by text not null,
  action text not null,
  election text,
  target text,
  detail jsonb not null default '{}'
);--> statement-breakpoint
create index live_log_election_idx on live.log (election, at desc);--> statement-breakpoint
do $$ begin
  if exists (select from pg_roles where rolname = 'ea_reader') then grant select on live.hold, live.log to ea_reader; end if;
  if exists (select from pg_roles where rolname = 'ea_poll') then grant select on live.hold to ea_poll; end if;
end $$;
