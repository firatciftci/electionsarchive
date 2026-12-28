import gzip
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import duckdb

R, X, W = (os.environ[k].rstrip("/") + "/" for k in ("RELEASE", "EXTRACTS", "WORK"))
OUT = W + "site/"
LIST = 1500
c = duckdb.connect(W + "book.duckdb")
c.execute(f"set memory_limit='{os.environ.get('MEMORY', '14GB')}'; set threads=10; set temp_directory='{W}tmp_book'; set preserve_insertion_order=false; attach '{W}stage.duckdb' as s (read_only)")


c.execute(
    r"""create or replace macro flip(n) as case when regexp_matches(n, '^[^,0-9]+, [^,0-9]+$') and not regexp_matches(n, ', (Jr|Sr|II|III|IV|V|MD|M\.D|PhD|Ph\.D|Esq|DDS|CPA|RN)\.?$', 'i') then regexp_replace(n, '^([^,]+), ([^,]+)$', '\2 \1') else n end"""
)


c.execute(
    """create or replace macro hued(path, party, color) as coalesce(color, case when starts_with(path,'us/') and party in ('DFL','Democrat','D Party','Dem. Party','Dem Party') then '#1a5fb4' when starts_with(path,'us/') and party in ('Rep. Party','R Party','Rep Party') then '#c01c28' end)"""
)


def split(name: str, source: str, owner: str, row: str, order: str) -> None:
    c.execute(f"""create or replace table {name} as with r as (select {owner} as owner, {row} as item, row_number() over (partition by {owner} order by {order})-1 i from {source})
        select owner, i//{LIST} ch, list(item order by i) items from r group by all""")


def tables() -> None:
    c.execute(f"create or replace table con as select * from read_parquet('{W}kv/c_*.parquet', union_by_name=true)")
    c.execute(
        f"create or replace table sums as select id::uuid id, turnout::varchar turnout, races::varchar races from read_ndjson('{X}sums.jsonl.zst', columns={{id:'varchar',turnout:'json',races:'json',err:'varchar'}}, maximum_object_size=100000000) where err is null qualify row_number() over (partition by id)=1"
    )
    c.execute("""create or replace table top as select ct.id, ct.election, ct.path, ct.name, ct.kind, ct.d, ct.district, case when x.kd='candidate' then flip(x.nm) else x.nm end nm, x.party, hued(ct.path, x.party, x.color) color, x.v, x.tot, x.won, con.units from (
        select ct.*, el.d from s.ct join s.el on el.id=ct.election) ct left join con on con.id=ct.id left join (
        select id, any_value(o[1][1]) nm, any_value(o[1][2]) party, any_value(o[1][3]) color, any_value(o[1][4]) v, any_value(o[1][6]) won, any_value(o[1][9]) kd, any_value(list_sum(list_transform(list_filter(o, lambda q: q[7] is null), lambda q: q[4]::double))) tot from (
            select id, list_sort(list_transform(o, lambda q, i: [case when q[6]='1' then '0' else '1' end || lpad(i::varchar, 6, '0')] || q)).list_transform(lambda q: q[2:]) o from con) group by 1) x on x.id=ct.id""")
    c.execute("""create or replace table ec as with recursive has as (select election id, count(*) n, count(nm) r from top group by 1),
        t as (select id root, id, 0 depth from s.el union all select t.root, e.id, depth+1 from t join s.el e on e.parent=t.id where depth<6)
        select root election, sum(n)::int n, sum(r)::int r from t join has using (id) group by 1""")
    c.execute("create or replace table live as select * from s.el e where e.d<date '2026-01-01' or exists (from ec where ec.election=e.id and r>0)")
    c.execute("create or replace table up as select path, name from s.pol")
    split("lc", "top", "election", "[path, name, kind, nm, party, color, case when tot>0 then round(100*v::double/tot,1)::varchar end, v, won]", "path")
    split("ls", "(select e.*, coalesce(n,0) n from live e left join ec on ec.election=e.id where parent is not null)", "parent", "[path, name, d::varchar, n::varchar]", "path")
    split(
        "le",
        "(select e.*, coalesce(n,0) n from live e left join ec on ec.election=e.id where e.parent is null or e.polity<>(select polity from s.el q where q.id=e.parent))",
        "polity",
        "[path, name, d::varchar, n::varchar, kind]",
        "d desc, path",
    )
    c.execute("create or replace table busy as select polity, count(*) n from live group by 1")
    split(
        "lp",
        "(select p.*, regexp_replace(path,'/[^/]+$','') parent, coalesce(n,0) n from s.pol p left join busy on busy.polity=p.id where contains(path,'/'))",
        "parent",
        "[path, name, kind, n::varchar]",
        "name",
    )
    c.execute("""create or replace table ups as select path, list([pre, name] order by length(pre)) up from (select p.path, q.path pre, q.name from (
        select path, unnest(list_transform(range(1, len(string_split(path,'/'))+1), lambda n: array_to_string(string_split(path,'/')[1:n],'/'))) pre from s.pol) p join s.pol q on q.path=p.pre) group by 1""")


def tiles() -> None:
    drawn = sorted({f[:-14] for f in os.listdir(W + "maps")})
    c.execute(f"create or replace table drawn as select unnest({drawn!r}) scheme")
    c.execute("""create or replace table plot as select a.k, a.id, a.scheme, a.name, regexp_extract(a.scheme, '^[a-z]+') cc from s.area a semi join drawn using (scheme)""")
    c.execute("""create or replace table seat as with child as (select p.id, p.name, regexp_replace(p.path,'/[^/]+$','') parent, split_part(p.path,'/',1) cc from s.pol p where contains(p.path,'/')),
        hit as (select child.id, child.parent, a.scheme, min(a.k) k from child join plot a on a.name=child.name and a.cc=child.cc group by child.id, child.parent, a.scheme having count(*)=1),
        best as (select parent, scheme from hit group by parent, scheme having count(*)>=4 qualify row_number() over (partition by parent order by count(*) desc, length(scheme), scheme)=1)
        select id, scheme, k from hit semi join best using (parent, scheme)""")
    print("seat", flush=True)
    c.execute(
        """create or replace table tree as with recursive t as (select id root, id, polity, 0 depth from live union all select t.root, e.id, e.polity, depth+1 from t join s.el e on e.parent=t.id where depth<2) from t"""
    )
    c.execute(
        """create or replace table spot0 as select x.id, x.election, x.path, x.d, x.nm, x.party, x.color, x.v, x.tot, x.won, a.scheme, a.k, x.district is null loose from top x left join plot a on a.id=x.district where x.nm is not null and (x.district is null or a.k is not null)"""
    )
    print("spots", c.execute("select count(*), (select count(*) from tree) from spot0").fetchone(), flush=True)
    c.execute("""create or replace table tile as with spot as (select t.root, x.* exclude (scheme, k, loose), x.scheme, x.k, string_split(x.path,'/')[-1] slug from tree t join spot0 x on x.election=t.id where not loose
            union all select t.root, x.* exclude (scheme, k, loose), seat.scheme, seat.k, string_split(x.path,'/')[-1] from tree t join spot0 x on x.election=t.id join seat on seat.id=t.polity where loose and t.depth>0),
        office as (select root, scheme, slug from spot group by 1,2,3 having count(distinct k)>=4),
        mixed as (select root, scheme from spot group by 1,2 having count(distinct path)>1.25*count(distinct k) and exists (from office o where o.root=spot.root and o.scheme=spot.scheme))
        select spot.* exclude (slug), case when mixed.root is not null then slug end slug from spot left join mixed using (root, scheme)
        qualify row_number() over (partition by spot.root, spot.scheme, case when mixed.root is not null then slug end, k order by d desc, tot desc nulls last, path)=1""")
    c.execute(
        """create or replace table hue_of as select root, scheme, slug, regexp_extract(regexp_replace(lower(nm), ',? (jr|sr|ii|iii)\\.?$', ''), '[^ ]+$') surname, mode(color) color from tile where color is not null and slug is not null group by all"""
    )
    c.execute(
        """create or replace table tile as select t.* exclude (color), coalesce(t.color, h.color) color from tile t left join hue_of h on h.root=t.root and h.scheme=t.scheme and h.slug=t.slug and h.surname=regexp_extract(regexp_replace(lower(t.nm), ',? (jr|sr|ii|iii)\\.?$', ''), '[^ ]+$')"""
    )
    print("tile", flush=True)
    c.execute("""create or replace table tiles as select root as owner, list({'s': scheme, 'g': slug, 'r': r} order by t desc nulls last, n desc) l from (
        select root, scheme, slug, count(*) n, sum(tot) t, list([k::varchar, color, nm, party, case when tot>0 then round(100*v::double/tot,1)::varchar end, won, path] order by k) r from tile group by 1,2,3 having count(*) between 4 and 1600
        qualify row_number() over (partition by root order by sum(tot) desc nulls last)<=5) group by 1""")
    print(c.execute("select count(*), sum(len(l)) from tiles").fetchone(), "maps of winners")


def history() -> None:
    c.execute("""create or replace table made as
        with whole as (select ct.election from s.ct left join con on con.id=ct.id left join s.area a on a.id=ct.district where ct.election not in (select id from sums where races<>'[]')
                group by 1 having count(*)>1 and count(*)=count(*) filter (where con.m=1 and ct.district is not null) and count(distinct a.scheme)=1),
            cast_ as (select ct.election, con.id, unnest(con.o) q from con join s.ct on ct.id=con.id where ct.election in (from whole)),
            named as (select election from cast_ where q[7] is null group by 1 having sum(q[4]::double) filter (where q[2] is not null) >= 0.95*sum(q[4]::double)),
            summed as (select election, coalesce(q[2], 'No party recorded') l, mode(q[3]) c, sum(q[4]::double) v, sum(coalesce(q[5]::int, case when q[6]='1' then 1 end)) n from cast_ where q[7] is null and election in (from named) group by 1,2),
            shared as (select *, sum(v) over (partition by election) t from summed)
        select election id, to_json([{'name': 'Party totals', 'path': null, 'count': any_value(k.n), 'size': nullif(sum(shared.n),0), 'options': list({'l': l, 's': null, 'c': c, 'v': v, 'p': case when t>0 then v/t end, 'n': shared.n} order by coalesce(shared.n,0) desc, v desc)[:60]}])::varchar races
        from shared join (select election, count(*) n from s.ct group by 1) k using (election) group by 1""")
    c.execute("create or replace table race as select id, turnout, case when sums.races is null or sums.races='[]' then made.races else sums.races end races from sums full join made using (id)")
    c.execute("update race set races=null, turnout=null where id in (select id from s.el where path='us/2026-11-03-general')")
    hues = []
    for i, races in c.execute("select r.id::varchar, races from race r where races is not null").fetchall():
        for q in json.loads(races):
            if q.get("options"):
                o = max(q["options"], key=lambda o: (o.get("n") or 0, o.get("v") or 0))
                hues.append((i, o.get("c"), o.get("l")))
                break
    import pyarrow as pa

    hue = pa.table({"id": [h[0] for h in hues], "color": [h[1] for h in hues], "lead": [h[2] for h in hues]})
    c.register("hue_rows", hue)
    c.execute("""create or replace table past as select polity, list([path, name, d::varchar, color, lead] order by d, path) h from (
        select e.polity, e.path, e.name, e.d, coalesce(h.color, t.color) color, coalesce(h.lead, t.nm) lead from live e left join hue_rows h on h.id::uuid=e.id
            left join (select election, any_value(color) color, any_value(nm) nm, count(*) n from top where nm is not null and (district is null or election in (select id from s.el where polity in (select polity from s.ct join s.el on el.id=ct.election group by 1 having count(distinct district)=1))) group by 1 having count(*)=1) t on t.election=e.id
        where e.kind='general' and coalesce(h.lead, t.nm) is not null qualify row_number() over (partition by e.polity order by e.d desc, e.path)<=160) group by 1 having count(*)>1""")
    print(c.execute("select (select count(*) from made), (select count(*) from past), (select count(*) from race)").fetchone(), "made, histories, races")


def pages() -> str:
    more = lambda t, on, tag: f"select {on}||chr(2)||'{tag}'||ch, to_json(items)::varchar from {t} "
    c.execute(f"""copy (select key, val from (
        select p.path as key, to_json({{t:'p', n:p.name, k:p.kind, i:p.iso, up:u.up[:-2], h:past.h, s:s0.items, sn:s1.n, e:e0.items, en:e1.n}})::varchar as val from s.pol p left join ups u on u.path=p.path left join past on past.polity=p.id
            left join (from lp where ch=0) s0 on s0.owner=p.path left join (select owner, sum(len(items))::int n from lp group by 1) s1 on s1.owner=p.path
            left join (from le where ch=0) e0 on e0.owner=p.id left join (select owner, sum(len(items))::int n from le group by 1) e1 on e1.owner=p.id
        union all {more("lp", "owner", "s")} where ch>0
        union all {more("le join s.pol p on p.id=owner", "p.path", "e")} where ch>0
        union all select e.path, to_json({{t:'e', n:e.name, k:e.kind, d:e.d, d2:e.d2, q:e.prec, up:u.up, r:race.races::json, v:race.turnout::json, m:case when tiles.owner is not null then 1 end, c:c0.items, cn:c1.n, s:s0.items, sn:s1.n}})::varchar from live e join s.pol p on p.id=e.polity left join ups u on u.path=p.path left join race on race.id=e.id left join (select owner from tiles) tiles on tiles.owner=e.id
            left join (from lc where ch=0) c0 on c0.owner=e.id left join (select owner, sum(len(items))::int n from lc group by 1) c1 on c1.owner=e.id
            left join (from ls where ch=0) s0 on s0.owner=e.id left join (select owner, sum(len(items))::int n from ls group by 1) s1 on s1.owner=e.id
        union all {more("lc join s.el e on e.id=owner", "e.path", "c")} where ch>0
        union all {more("ls join s.el e on e.id=owner", "e.path", "s")} where ch>0
        union all select e.path||chr(2)||'m', to_json(l)::varchar from tiles join s.el e on e.id=owner
        union all select ct.path, to_json({{t:'c', n:ct.name, k:ct.kind, g:ct.mag, w:ct.round, d:e.d, q:e.prec, up:list_append(u.up, [e.path, e.name]), st:con.stage, rk:con.rk, m:con.m, un:con.units, b:con.src, bt:con.src_title, bu:con.url, o:case when starts_with(ct.path,'us/') then list_transform(con.o, lambda q: [q[1], q[2], hued(ct.path, q[2], q[3])] || q[4:]) else con.o end, a:con.t, l:con.l}})::varchar
            from s.ct ct join s.el e on e.id=ct.election join s.pol p on p.id=e.polity left join ups u on u.path=p.path left join con on con.id=ct.id
        ) order by key) to '{W}pages.parquet' (compression zstd, row_group_size 20000)""")
    return W + "pages.parquet"


def units() -> str:
    c.execute(f"copy (select key, val from read_parquet('{W}kv/u_*.parquet') order by key) to '{W}units.parquet' (compression zstd, row_group_size 2000)")
    return W + "units.parquet"


FOLD = "trim(regexp_replace(lower(strip_accents(replace(replace(replace({0},'ı','i'),'ß','ss'),'ø','o'))),'[^\\p{{L}}\\p{{N}}]+',' ','g'))"


def people() -> str:
    c.execute(f"""create or replace table who as select any_value(name) as name, f, list([path, party, won] order by path) r, bool_or(won='1') w from (
        select flip(o.name) as name, {FOLD.format("flip(o.name)")} f, ct.path, o.party, case when w.won then '1' end won, coalesce(o.person::varchar, o.id::varchar) pid
        from s.opt o join s.ct on ct.id=o.contest left join (select r.contest, w.oid, bool_or(w.won) won from s.won w join s.rs r on r.id=w.rs where r.dft group by 1,2) w on w.oid=o.id where o.kind='candidate' and o.person is not null and length(o.name)>1)
        group by pid, f""")
    c.execute(f"""copy (select key, val from (
        select string_split(f,' ')[-1]||' '||f as key, json_array(name, r)::varchar as val from who where f<>''
        union all select string_split(f,' ')[-2]||' '||f, json_array(name, r)::varchar from who where w and len(string_split(f,' '))>2) order by key) to '{W}people.parquet' (compression zstd, row_group_size 20000)""")
    return W + "people.parquet"


def places() -> str:
    c.execute(f"""copy (select distinct tok||' '||f as key, to_json([name, path, kind, up])::varchar as val from (
        select name, p.path, kind, f, unnest(string_split(f,' ')) tok, array_to_string(list_transform(u.up[:-2], lambda q: q[2]),', ') up from (select *, {FOLD.format("name")} f from s.pol where name is not null) p left join ups u on u.path=p.path)
        where length(tok)>1 or f=tok order by key) to '{W}places.parquet' (compression zstd, row_group_size 20000)""")
    return W + "places.parquet"


def home() -> None:
    schemes = dict(c.execute("select code, noun from s.scheme").fetchall())
    maps: dict[str, list[str]] = {}
    shutil.rmtree(OUT + "maps", ignore_errors=True)
    shutil.copytree(W + "maps", OUT + "maps")
    for f in sorted(os.listdir(OUT + "maps")):
        maps.setdefault(f[:-14], []).append(f[-13:-3])
    rows = c.execute("""select p.path, p.name, (select min(a.k) from s.area a where a.scheme='world.country' and a.name=p.name) k,
        count(distinct e.id) elections, count(ct.id) contests, min(year(e.d)) y0, max(year(e.d)) y1 from s.pol p join s.el e on split_part(e.path,'/',1)=p.path join s.ct on ct.election=e.id where not contains(p.path,'/') group by all order by contests desc""").fetchall()
    keys = ("path", "name", "k", "elections", "contests", "from", "to")
    credits = dict(
        c.execute(f"select column0, list(distinct trim(column1) order by trim(column1)) from read_csv('{X}credits.csv', header=false, all_varchar=true) where column1<>'' group by 1").fetchall()
    )
    body = {"countries": [dict(zip(keys, r)) for r in rows], "schemes": schemes, "maps": maps, "credits": {k: v for k, v in credits.items() if k in maps}}
    print(len(rows), "countries", [r[:2] for r in rows if r[2] is None], "off the map", seal((OUT + "home.gz", json.dumps(body, separators=(",", ":"), ensure_ascii=False))))


def heads() -> None:
    rows = c.execute("""select path, name, d, r from (
        select path, name, null::varchar d, null::varchar r, 0 o, length(path) n from s.pol where not contains(path,'/') and exists (from s.el where polity=pol.id or starts_with(el.path, pol.path||'/'))
        union all select e.path, e.name, e.d::varchar, race.races, 1+length(p.path)-length(replace(p.path,'/','')), -coalesce(ec.n,0) from live e join s.pol p on p.id=e.polity left join race on race.id=e.id left join ec on ec.election=e.id where e.name is not null
        ) order by o, n, path limit 18000""").fetchall()
    out = []
    for path, name, d, r in rows:
        races = [q for q in json.loads(r) if q.get("options")] if r else []
        out.append([path, name, d, [[q["name"], [[o["l"], o["v"], o["n"]] for o in q["options"][:6]]] for q in races[:4]]])
    with open(OUT + "../heads.json", "w") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))


def seal(job: tuple[str, str]) -> int:
    file, text = job
    data = gzip.compress(text.encode(), 7, mtime=0)
    with open(file, "wb") as f:
        f.write(data)
    return len(data)


def shard(name: str, file: str, raw: int) -> None:
    s = time.time()
    shutil.rmtree(OUT + name, ignore_errors=True)
    os.makedirs(OUT + name)
    firsts: list[str] = []

    def blocks():
        rows, size = [], 0
        cur = duckdb.connect().execute(f"select key, val from read_parquet('{file}')")
        while batch := cur.fetchmany(2000):
            for k, v in batch:
                if size + len(v) > raw and rows:
                    yield rows
                    rows, size = [], 0
                rows.append(f"{k}\t{v}")
                size += len(k) + len(v)
        yield rows

    total = 0
    with ProcessPoolExecutor(10) as pool:
        pending = []
        for i, rows in enumerate(blocks()):
            firsts.append(rows[0].split("\t", 1)[0])
            pending.append(pool.submit(seal, (f"{OUT}{name}/{i}.gz", "\n".join(rows))))
            if len(pending) > 40:
                total += pending.pop(0).result()
        total += sum(p.result() for p in pending)
    seal((f"{OUT}{name}/index.gz", "\n".join(firsts)))
    print(name, len(firsts), "blocks", total // 1000000, "MB", round(time.time() - s), "s", flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    todo = sys.argv[1:] or ["tables", "tiles", "history", "pages", "units", "people", "places", "home", "heads"]
    for step in todo:
        s = time.time()
        made = globals()[step]()
        print(step, round(time.time() - s), "s", flush=True)
        if made:
            shard(step, made, {"pages": 1_000_000, "units": 1_600_000, "people": 900_000, "places": 400_000}[step])
