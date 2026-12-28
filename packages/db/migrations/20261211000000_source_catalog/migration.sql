create type source_category as enum (
  'authorities', 'local', 'legislatures', 'boundaries', 'records', 'research', 'reference', 'print', 'news', 'parties',
  'live'
);
--> statement-breakpoint
create type source_supply as enum ('results', 'candidates', 'boundaries', 'live', 'people', 'parties', 'reference');
--> statement-breakpoint
create table source_catalog (
  id text primary key check (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  category source_category not null,
  ordinal smallint not null,
  name text not null check (btrim(name) <> ''),
  url text,
  countries text[] not null default '{}',
  supplies source_supply[] not null,
  license text,
  about text,
  quote_text text,
  quote_url text,
  quote_lang text,
  is_group boolean not null default false,
  publishers text[] not null default '{}',
  rank smallint,
  match text,
  kinds source_kind[] not null default '{}',
  feeds jsonb not null default '[]' check (jsonb_typeof(feeds) = 'array'),
  changeset_id uuid not null references changeset (id),
  recorded_from timestamptz not null default now(),
  unique (ordinal) deferrable initially deferred,
  unique (rank) deferrable initially deferred,
  check (num_nulls(quote_text, quote_url, quote_lang) in (0, 3)),
  check ((rank is null) = (match is null and kinds = '{}'))
);
--> statement-breakpoint
comment on table source_catalog is
  'The curated catalog of publishers that /sources and the release list: a source links to an entry through source.catalog_id, else by its exact publisher in publishers, else to the lowest-ranked group whose match pattern fits its publisher or whose kinds hold one of its publisher''s kinds';
--> statement-breakpoint
create index source_catalog_changeset_id_idx on source_catalog (changeset_id);
--> statement-breakpoint
select ea_version('source_catalog'::regclass);
--> statement-breakpoint
alter table source_catalog_history replica identity full;
--> statement-breakpoint
alter table source add column catalog_id text references source_catalog (id);
--> statement-breakpoint
comment on column source.catalog_id is
  'The source_catalog entry the pipeline that declares this source names for it; null falls back to the catalog''s publisher lists and groups';
--> statement-breakpoint
create index source_catalog_id_idx on source (catalog_id) where catalog_id is not null;
--> statement-breakpoint
alter table source_history add column catalog_id text;
--> statement-breakpoint
create or replace function source_capture() returns trigger language plpgsql as $$
begin
  insert into source_history (
    id, kind, publisher, title, url, license, license_url, attribution, notes, changeset_id, recorded_from, recorded,
    superseded_by, catalog_id
  )
  select
    o.id, o.kind, o.publisher, o.title, o.url, o.license, o.license_url, o.attribution, o.notes, o.changeset_id,
    o.recorded_from, tstzrange(least(o.recorded_from, now()), now()), ea_current_changeset(), o.catalog_id
  from old_rows o;
  return null;
end $$;
--> statement-breakpoint
create view source_entry as
with publisher as (
  select publisher, array_agg(distinct kind) as kinds from source group by publisher
), resolved as (
  select p.publisher, coalesce(
    (select c.id from source_catalog c where p.publisher = any(c.publishers) order by c.ordinal limit 1),
    (select c.id from source_catalog c
     where c.rank is not null and (c.kinds && p.kinds or p.publisher ~ c.match)
     order by c.rank limit 1)
  ) as catalog_id
  from publisher p
)
select s.id as source_id, coalesce(s.catalog_id, r.catalog_id) as catalog_id
from source s join resolved r on r.publisher = s.publisher;
--> statement-breakpoint
comment on view source_entry is
  'Each source''s source_catalog entry: its own catalog_id, else the entry that lists its publisher, else the lowest-ranked group that fits; null when none does';
--> statement-breakpoint
do $$ begin
  if exists (select from pg_roles where rolname = 'ea_reader') then grant select on source_catalog, source_entry to ea_reader; end if;
end $$;
