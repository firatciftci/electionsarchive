create table core_merge (
  entity_id uuid primary key,
  into_id uuid not null
);
--> statement-breakpoint
create index core_merge_into_idx on core_merge (into_id) include (entity_id);
--> statement-breakpoint
create function ea_core_merge() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op <> 'INSERT' then
    delete from core_merge where entity_id = old.entity_id;
  end if;
  if tg_op <> 'DELETE' then
    insert into core_merge (entity_id, into_id)
    select new.entity_id, new.into_id from entity e where e.id = new.entity_id and e.type <> 'person'
    on conflict (entity_id) do update set into_id = excluded.into_id;
  end if;
  return null;
end
$$;
--> statement-breakpoint
create trigger ea_core_merge after insert or update or delete on entity_merge
for each row execute function ea_core_merge();
--> statement-breakpoint
insert into core_merge (entity_id, into_id)
select m.entity_id, m.into_id from entity_merge m join entity e on e.id = m.entity_id where e.type <> 'person';
--> statement-breakpoint
create table result_pool (
  result_set_k integer not null,
  unit_k integer not null,
  primary key (result_set_k, unit_k)
);
--> statement-breakpoint
create function ea_result_pool(sets integer[]) returns void language sql as $$
  delete from result_pool where result_set_k = any(sets);
  insert into result_pool (result_set_k, unit_k)
  with recursive wanted as materialized (
    select s.k, e.polity_id from result_set s join election e on e.id = s.election_id where s.k = any(sets)
  ),
  under(root, id) as (
    select distinct polity_id, polity_id from wanted
    union
    select under.root, p.polity_id from polity_parent p join under on p.parent_id = under.id
  )
  select w.k, u.k
  from wanted w
  cross join lateral (
    select distinct v.unit_k from result_value v where v.result_set_k = w.k offset 0
  ) v
  cross join lateral (
    select u.k, u.polity_id from reporting_unit u
    where u.k = v.unit_k and u.area_id is null and u.area_relation = 'unlocated'
      and (u.kind <> 'standard' or u.parent_id is null)
    offset 0
  ) u
  where exists (select from under where under.root = w.polity_id and under.id = u.polity_id);
$$;
--> statement-breakpoint
insert into result_pool (result_set_k, unit_k)
with recursive up(k, id) as (
  select u.k, u.polity_id from reporting_unit u
  where u.area_id is null and u.area_relation = 'unlocated' and (u.kind <> 'standard' or u.parent_id is null)
  union
  select up.k, p.parent_id from polity_parent p join up on p.polity_id = up.id
),
units as (
  select distinct k from up order by k
),
held as materialized (
  select distinct v.result_set_k, v.unit_k
  from units cross join lateral (
    select x.result_set_k, x.unit_k from result_value x where x.unit_k = units.k offset 0
  ) v
)
select h.result_set_k, h.unit_k from held h
join result_set s on s.k = h.result_set_k
join election e on e.id = s.election_id
join up on up.k = h.unit_k and up.id = e.polity_id;
--> statement-breakpoint
create index contest_election_owner_idx on contest (election_id, (coalesce(body_id, office_id)));
--> statement-breakpoint
create index contest_option_named_party_idx on contest_option (party_id) include (contest_id) where party_id is not null;
--> statement-breakpoint
create index outcome_winner_idx on outcome (option_id) include (kind, candidacy_id, result_set_id) where kind in ('elected', 'won');
--> statement-breakpoint
create index contest_option_parent_party_idx on contest_option (parent_option_id) include (party_id, id) where party_id is not null and parent_option_id is not null;
--> statement-breakpoint
create index party_independent_group_idx on party (id) where kind = 'independent_group';
--> statement-breakpoint
create table pooled_list (
  option_id uuid primary key
);
--> statement-breakpoint
create function ea_pooled_list(sets integer[]) returns void language sql as $$
  insert into pooled_list (option_id)
  select distinct pl.id from result_set s
  join outcome y on y.result_set_id = s.id and y.kind = 'elected' and y.candidacy_id is null
  join contest_option ch on ch.id = y.option_id and ch.party_id is not null
  join contest_option pl on pl.id = ch.parent_option_id and pl.kind = 'list' and pl.party_id is distinct from ch.party_id
  where s.k = any(sets)
  on conflict do nothing;
$$;
--> statement-breakpoint
insert into pooled_list (option_id)
  select distinct pl.id from result_set s
  join outcome y on y.result_set_id = s.id and y.kind = 'elected' and y.candidacy_id is null
  join contest_option ch on ch.id = y.option_id and ch.party_id is not null
  join contest_option pl on pl.id = ch.parent_option_id and pl.kind = 'list' and pl.party_id is distinct from ch.party_id;
--> statement-breakpoint
grant select on core_merge, result_pool, pooled_list to ea_reader;
--> statement-breakpoint
grant select, insert, update, delete on core_merge, result_pool, pooled_list to ea_loader, ea_poll;
--> statement-breakpoint
analyze core_merge, result_pool, pooled_list, contest, outcome, contest_option;
