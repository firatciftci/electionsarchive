import glob
import os
import re
import sys
import time

import duckdb

R, W = os.environ["RELEASE"].rstrip("/") + "/", os.environ["WORK"].rstrip("/") + "/"
os.makedirs(W + "kv", exist_ok=True)
MEASURES = [1, 10, 9, 8, 7, 13, 11, 12, 16, 17, 18, 19, 26, 27, 28, 29, 30]
NUM = "case when {0} = floor({0}) then {0}::bigint::varchar else round({0},3)::varchar end"


def jobs() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in sorted(glob.glob(R + "*_results_*.parquet")):
        m = re.search(r"_results_([^_]+)_(.+?)(_\d+)?\.parquet$", f)
        assert m
        out.setdefault(f"{m[1]}_{m[2]}", []).append(f)
    return out


def run(job: str, files: list[str], part: int, parts: int) -> None:
    s = time.time()
    c = duckdb.connect()
    c.execute(
        f"set memory_limit='{os.environ.get('MEMORY', '14GB')}'; set threads={os.environ.get('THREADS', '10')}; set preserve_insertion_order=false; set temp_directory='{W}tmp_{job}'; attach '{W}stage.duckdb' as s (read_only)"
    )
    rank = f"list_position({MEASURES}, measure)"
    c.execute(f"""create temp table raw as select rs, unit_k, option_k, measure, arg_min(v, r) v from (
        select result_set_k rs, unit_k, option_k, measure, coalesce(count_round,0) r, sum(value::double) v from read_parquet({files!r}) where {parts}=1 or result_set_k in (select k from s.rs where hash(contest)%{parts}={part}) group by all) group by all""")
    c.execute(f"""create temp table pick as select r.*, x.units, x.m, row_number() over (partition by contest order by rn) i,
        max(x.units) over (partition by contest) mu from s.rs r join (
        select rs, count(distinct unit_k) units, arg_min(measure, {rank}) filter (option_k<>0 and {rank} is not null) m from raw group by 1) x on x.rs=r.k semi join s.ct on ct.id=r.contest""")
    c.execute("""create temp table use as select *, i=1 as main from pick where i=1 or (units=mu and units>1 and stage not in ('alternative','notional'))
        qualify row_number() over (partition by contest, i=1 order by rn)=1""")
    c.execute("""create temp table o as select o.*, row_number() over (partition by o.contest order by child, coalesce(t.v,0) desc, coalesce(pos,99999), o.k)-1 as idx, t.v
        from s.opt o semi join use on use.contest=o.contest left join (select option_k, sum(v) v from raw join use u on u.k=raw.rs and u.main and raw.measure=u.m group by 1) t on t.option_k=o.k""")
    c.execute("""create temp table cell as
        select u.contest, u.main, u.k rs, 'u:'||un.scheme lv, coalesce(sc.rank,99)+50 as ord, raw.unit_k id, case when option_k=0 then -measure else option_k end ok, v
        from raw join use u on u.k=raw.rs join s.unit un on un.k=raw.unit_k left join s.scheme sc on sc.code=un.scheme where u.units>1 and (option_k=0 and measure in (2,3,4,5,6) or option_k<>0 and measure=u.m)
        union all
        select u.contest, u.main, u.k, 'a:'||a.scheme, coalesce(sc.rank,99), r.area_k, case when opt=0 then -measure else opt end, v
        from s.roll r join use u on u.k=r.rs join s.area a on a.k=r.area_k left join s.scheme sc on sc.code=a.scheme where u.units>1 and (opt=0 and measure in (2,3,4,5,6) or opt<>0 and measure=u.m)""")
    c.execute("""create temp table lv as select *, row_number() over (partition by contest order by ord, n, lv)-1 li from (
        select *, row_number() over (partition by contest, substr(lv,3) order by n desc, lv, main desc) q from (
        select contest, lv, main, rs, any_value(ord) ord, count(distinct id) n from cell group by 1,2,3,4)) where q=1 and n>1""")
    c.execute("create temp table ids as select distinct contest, l.li, l.lv[1:1]='u' as isu, c.id from lv l join cell c using (contest, lv, rs)")
    c.execute("""create temp table nm as
        select true as isu, u.k id, u.name, u.area_k, u.parent_k, coalesce(p.name, u.parent_u::varchar) pname from s.unit u semi join (select id from ids where isu) i on i.id=u.k left join s.area p on p.k=u.parent_k
        union all
        select false, a.k, a.name, a.k, p.k, p.name from s.area a semi join (select id from ids where not isu) i on i.id=a.k left join s.area p on p.id=a.parent""")
    c.execute(
        """create temp table ur as select contest, li, id, name, area_k, parent_k, row_number() over (partition by contest, li order by pname nulls last, parent_k, name, id)-1 r from ids join nm using (isu, id)"""
    )
    c.execute(
        """create temp table cut as select l.*, greatest(200, least(2500, 120000 // greatest(1, k.n)))::int size from lv l join (select contest, count(*) n from o group by 1) k using (contest)"""
    )
    c.execute(
        """create temp table col as select contest, li, ch, ox, string_agg(case when gap=0 then t else gap::varchar||'_'||t end, ',' order by r) as s from (
        select contest, li, ch, ox, r, t, r - coalesce(lag(r) over (partition by contest, li, ch, ox order by r), ch*size-1) - 1 as gap from (
        select l.contest, l.li, ur.r, ur.r // l.size as ch, l.size, coalesce(o.idx, c.ok) ox, """
        + NUM.format("c.v")
        + """ as t
        from cell c join cut l using (contest, lv, rs) join ur on ur.contest=l.contest and ur.li=l.li and ur.id=c.id left join o on o.k=c.ok where c.ok<0 or o.idx is not null)) group by all"""
    )
    c.execute(
        """create temp table rowsx as select ur.contest, ur.li, r // size as ch, list(name order by r) n, list(area_k order by r) a, list(parent_k order by r) p from ur join cut using (contest, li) group by all"""
    )
    c.execute("""create temp table lm as select contest, list({'s': substr(lv,3), 'n': n, 'z': size, 'f': main, 'p': f} order by li) l from cut join (
        select contest, li, list(p[1] order by ch) f from rowsx group by all) using (contest, li) group by 1""")
    c.execute(f"""copy (
        select ct.path || chr(1) || li || '.' || ch as key, to_json({{'n': n, 'a': a, 'p': p, 'v': v}})::varchar as val from rowsx join (
            select contest, li, ch, map(list(ox::varchar), list(s)) v from col group by all) using (contest, li, ch) join s.ct on ct.id=contest
        ) to '{W}kv/u_{job}.parquet' (compression zstd)""")
    c.execute(f"""copy (
        with acc as (select rs, map(list(measure), list(v)) t from (select rs, measure, sum(v) v from raw where option_k=0 and measure in (2,3,4,5,6) group by 1,2) group by 1),
        ops as (select o.contest, list([o.name, o.party, o.color, o.v::varchar, w.seats::varchar, case when w.won then '1' end, case when o.child then '1' end, case when o.inc then '1' end, o.kind] order by idx) o,
            list(o.person::varchar order by idx) pe from o join use u on u.contest=o.contest and u.main left join s.won w on w.rs=u.id and w.oid=o.id group by 1)
        select ct.id, u.stage, u.kind rk, u.m, u.units, u.src, u.src_title, u.url, ops.o, ops.pe, acc.t, lm.l
        from use u join s.ct on ct.id=u.contest left join ops on ops.contest=u.contest left join acc on acc.rs=u.k left join lm on lm.contest=u.contest where u.main
        ) to '{W}kv/c_{job}.parquet' (compression zstd)""")
    n = c.execute(f"select count(*), max(length(val)), sum(length(val)) from '{W}kv/u_{job}.parquet'").fetchone()
    print(job, n, os.path.getsize(f"{W}kv/u_{job}.parquet") // 1000000, os.path.getsize(f"{W}kv/c_{job}.parquet") // 1000000, round(time.time() - s), flush=True)


SPLIT = 14_000_000
for job, files in sorted(jobs().items(), key=lambda j: sum(os.path.getsize(f) for f in j[1])):
    size = sum(os.path.getsize(f) for f in files)
    parts = 1 if size < 2 * SPLIT else size // SPLIT + 1
    for part in range(parts):
        name = job if parts == 1 else f"{job}.{part}"
        if (len(sys.argv) > 1 and not re.search(sys.argv[1], job)) or os.path.exists(f"{W}kv/c_{name}.parquet") or os.path.exists(f"{W}kv/c_{job}.parquet"):
            continue
        run(name, files, part, parts)
