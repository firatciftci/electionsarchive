create table live.board (
  feed_id text not null references live.feed (id) on delete cascade,
  key text not null,
  as_of timestamptz not null,
  fetch_id bigint not null references live.fetch (id) on delete cascade,
  sha256 text not null,
  doc jsonb not null,
  primary key (feed_id, key, as_of)
);
