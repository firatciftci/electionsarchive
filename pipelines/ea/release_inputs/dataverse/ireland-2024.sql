-- Run in DuckDB from the directory containing the extracted main dataset.
with questions as (
    select contest_id, case when body like '%(Care)%' then 'Care' else 'Family' end as question
    from 'cc-by_ballot_question_text.parquet'
    where kind = 'text' and lang = 'en'
      and (body like '%(Care) Bill 2023' or body like '%(The Family) Bill 2023')
), counts as (
    select q.question, r.contest_id, r.source_id, v.unit_k, m.code, o.ballot_label, v.value
    from 'cc-by_results_ie_*.parquet' v
    join 'cc-by_result_set*.parquet' r on r.k = v.result_set_k
    join questions q on q.contest_id = r.contest_id
    join 'cc-by_election.parquet' e on e.id = r.election_id
    join 'cc-by_measure.parquet' m on m.id = v.measure
    left join 'cc-by_contest_option*.parquet' o on o.k = v.option_k
    where e.date_from = date '2024-03-08' and e.status = 'held'
      and r.status = 'active' and r.stage = 'official' and r.is_default
      and v.channel = 0 and v.count_round = 0
)
select c.question, u.code as constituency_code,
    sum(c.value) filter (where c.code = 'registered')::bigint as registered,
    sum(c.value) filter (where c.code = 'ballots_cast')::bigint as ballots_cast,
    sum(c.value) filter (where c.code = 'invalid')::bigint as invalid,
    sum(c.value) filter (where c.code = 'valid')::bigint as valid,
    sum(c.value) filter (where c.code = 'votes' and c.ballot_label = 'Yes')::bigint as yes_votes,
    sum(c.value) filter (where c.code = 'votes' and c.ballot_label = 'No')::bigint as no_votes,
    c.contest_id, s.url as source
from counts c
join 'cc-by_reporting_unit_[0-9]*.parquet' u on u.k = c.unit_k
join 'cc-by_source.parquet' s on s.id = c.source_id
group by all
order by question, constituency_code;
