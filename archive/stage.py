import os
import sys
import time

import duckdb

R = os.environ["RELEASE"].rstrip("/") + "/"
X = os.environ["EXTRACTS"].rstrip("/") + "/"
W = os.environ["WORK"].rstrip("/") + "/"
c = duckdb.connect(W + "stage.duckdb")
c.execute(f"set memory_limit='{os.environ.get('MEMORY', '13GB')}'; set threads={os.environ.get('THREADS', '10')}; set preserve_insertion_order=false; set temp_directory='{W}tmp'")


def files(name: str) -> str:
    import glob
    import re

    found = [f for f in glob.glob(R + "*.parquet") if re.search(rf"/(cc-by|cc-by-sa|odbl)_{name}(_\d+)?\.parquet$", f)]
    return f"read_parquet({found!r}, union_by_name=true)"


STEPS = {
    "nm": f"""select entity_id::uuid id, arg_max(text, (is_preferred::int*2 + (lang='en')::int*8 + (kind='transliteration')::int*4 + (kind='official')::int, coalesce(valid_from, date '0001-01-01'))) as text,
        arg_min(text, length(text)) filter (kind in ('short','abbreviation','acronym')) as short
        from {files("name")} group by 1""",
    "slug": f"select column0::uuid id, column1 path from read_csv('{X}slug.csv.gz', header=false, columns={{'column0':'varchar','column1':'varchar','column2':'varchar'}}) where column2='t'",
    "pol": f"""select p.id::uuid id, s.path, n.text as name, p.kind, p.iso_code iso from {files("polity")} p join slug s on s.id=p.id::uuid left join nm n on n.id=p.id::uuid""",
    "el": f"""select e.id::uuid id, s.path, n.text as name, e.kind, e.date_from d, e.date_to d2, e.date_precision prec, e.polity_id::uuid polity, e.parent_id::uuid parent
        from {files("election")} e join slug s on s.id=e.id::uuid left join nm n on n.id=e.id::uuid where e.status in ('held','annulled') and e.date_from < date '2026-12-05'""",
    "ct": f"""select c.id::uuid id, s.path, n.text as name, c.kind, c.magnitude mag, c.election_id::uuid election, c.district_area_id::uuid district, c.round_number round, c.default_result_kind drk, c.boundary_set_id::uuid bs
        from {files("contest")} c join slug s on s.id=c.id::uuid semi join el on el.id=c.election_id::uuid left join nm n on n.id=c.id::uuid""",
    "party": f"""select p.id::uuid id, coalesce(n.text,n.short) as name, n.short, k.color from {files("party")} p left join nm n on n.id=p.id::uuid
        left join (select party_id, arg_max(color, coalesce(valid_from, date '0001-01-01')) color from {files("party_color")} group by 1) k on k.party_id=p.id""",
    "cand": f"""select option_id::uuid oid, count(*) n, arg_min(coalesce(ballot_name, pn.text), coalesce(list_position,0)) as name, arg_min(person_id::uuid, coalesce(list_position,0)) person,
        bool_or(is_incumbent) inc, arg_min(member_of_party_id::uuid, coalesce(list_position,0)) party from {files("candidacy")} left join nm pn on pn.id=person_id::uuid
        where option_id is not null group by 1""",
    "won": f"select result_set_id::uuid rs, option_id::uuid oid, max(seats) seats, bool_or(kind in ('elected','won','winner','approved','passed')) won, any_value(kind) kind from {files('outcome')} where option_id is not null group by 1,2",
    "opt": f"""select o.k, o.id::uuid id, o.contest_id::uuid contest, o.kind, o.ballot_position pos, o.parent_option_id is not null child,
        case when o.kind='candidate' then coalesce(cd.name, o.ballot_label, n.text) else coalesce(n.text, o.ballot_label, a.text, p.name, cd.name) end as name,
        coalesce(p.short, p.name, a.short, a.text) party, p.color, cd.person, cd.inc
        from {files("contest_option")} o left join cand cd on cd.oid=o.id::uuid left join nm n on n.id=o.id::uuid
        left join party p on p.id=coalesce(o.party_id::uuid, case when o.kind='candidate' then cd.party end) left join nm a on a.id=o.alliance_id::uuid""",
    "rs": f"""select r.k, r.id::uuid id, r.contest_id::uuid contest, r.stage, r.kind, r.is_default dft, r.completeness comp, coalesce(s.publisher, s.title) src, s.title src_title, s.url,
        row_number() over (partition by r.contest_id order by r.is_default desc, array_position(['court_revised','recount','certified','official','preliminary','alternative','notional'], r.stage), coalesce(r.completeness,0) desc, r.k) rn
        from {files("result_set")} r left join {files("source")} s on s.id=r.source_id where r.status='active' and r.contest_id is not null""",
    "ap": f"select area_id::uuid id, arg_max(parent_id::uuid, coalesce(valid_from, date '0001-01-01')) parent from {files('area_parent')} group by 1",
    "area": f"select a.k, a.id::uuid id, a.scheme_code scheme, n.text as name, ap.parent from {files('area')} a left join nm n on n.id=a.id::uuid left join ap on ap.id=a.id::uuid",
    "unit": f"""select u.k, u.scheme_code scheme, coalesce(n.text, a.name, u.code) as name, u.code, a.k area_k, coalesce(pa.k, qa.k) parent_k, qu.k parent_u, u.kind
        from {files("reporting_unit")} u left join nm n on n.id=u.id::uuid left join area a on a.id=u.area_id::uuid left join area qa on qa.id=a.parent
        left join (select k, id::uuid id, area_id::uuid area_id from {files("reporting_unit")}) qu on qu.id=u.parent_id::uuid left join area pa on pa.id=qu.area_id""",
    "scheme": f"select code, rank, noun, kind from {files('scheme')}",
    "roll": f"select column0 rs, column1 area_k, column2 opt, column3 measure, column4 round, column5::double v from read_csv('{X}rollup.csv.zst', header=false, columns={{'column0':'int','column1':'int','column2':'int','column3':'smallint','column4':'smallint','column5':'double'}})",
}
have = {r[0] for r in c.execute("show tables").fetchall()}
for name, sql in STEPS.items():
    if name in have and name not in sys.argv[1:]:
        continue
    if name == "roll" and not os.path.exists(X + "rollup.ok"):
        continue
    s = time.time()
    c.execute(f"create or replace table {name} as {sql}")
    print(name, c.execute(f"select count(*) from {name}").fetchone()[0], round(time.time() - s), flush=True)
