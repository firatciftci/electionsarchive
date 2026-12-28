import glob
import gzip
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import duckdb
import numpy as np
import shapely
from shapely import affinity

R, W = os.environ["RELEASE"].rstrip("/") + "/", os.environ["WORK"].rstrip("/") + "/"
OUT = W + "maps/"
SKIP = {"us.precinct", "us.vtd", "us.restricted_precinct", "us.nyc_ed"}
FAR = 40_000
MOST = 90


def us(xy: np.ndarray) -> np.ndarray:
    lon, lat = np.radians(np.where(xy[:, 0] > 0, xy[:, 0] - 360, xy[:, 0])), np.radians(xy[:, 1])

    def albers(l0: float, p0: float, p1: float, p2: float) -> tuple[np.ndarray, np.ndarray]:
        l0, p0, p1, p2 = map(math.radians, (l0, p0, p1, p2))
        n = (math.sin(p1) + math.sin(p2)) / 2
        k = math.cos(p1) ** 2 + 2 * n * math.sin(p1)
        r = np.sqrt(np.maximum(k - 2 * n * np.sin(lat), 0)) / n
        r0 = math.sqrt(k - 2 * n * math.sin(p0)) / n
        return r * np.sin(n * (lon - l0)), r0 - r * np.cos(n * (lon - l0))

    x, y = albers(-96, 38, 29.5, 45.5)
    ax, ay = albers(-154, 50, 55, 65)
    hx, hy = albers(-157, 13, 8, 18)
    ak, hi = np.degrees(lat) > 50.5, (np.degrees(lat) < 23.5) & (np.degrees(lon) < -150)
    x = np.where(ak, ax * 0.35 - 0.307, np.where(hi, hx - 0.205, x))
    y = np.where(ak, ay * 0.35 - 0.231, np.where(hi, hy - 0.31, y))
    return np.stack([x, y], 1) * 57.3


def world(xy: np.ndarray) -> np.ndarray:
    lon, t = np.radians(xy[:, 0]), np.arcsin(np.sin(np.radians(xy[:, 1])) * math.sqrt(3) / 2)
    a = (1.340264, -0.081106, 0.000893, 0.003796)
    d = a[0] + 3 * a[1] * t**2 + t**6 * (7 * a[2] + 9 * a[3] * t**2)
    return np.stack([2 * math.sqrt(3) * lon * np.cos(t) / (3 * d), a[3] * t**9 + a[2] * t**7 + a[1] * t**3 + a[0] * t], 1) * 57.3


def path(g: shapely.Geometry, s: float, x0: float, y1: float, least: float) -> str:
    out = []
    polys = [p for p in shapely.get_parts(g) if p.geom_type == "Polygon"]
    polys.sort(key=lambda p: -p.area)
    for i, p in enumerate(polys):
        if i and p.area < least:
            break
        for ring in (p.exterior, *p.interiors):
            q = np.rint(np.stack([(shapely.get_coordinates(ring)[:, 0] - x0) * s, (y1 - shapely.get_coordinates(ring)[:, 1]) * s], 1)).astype(int)
            d = np.diff(q, axis=0)
            d = d[(d != 0).any(1)][:-1]
            if len(d) >= 2:
                out.append(f"M{q[0][0]} {q[0][1]}l" + " ".join(f"{a} {b}" for a, b in d).replace(" -", "-") + "z")
    return "".join(out)


def build(job: tuple[str, list[str], list[str]]) -> list[tuple[str, str, int, int] | None]:
    scheme, days, files = job
    c = duckdb.connect()
    c.execute(f"set threads=1; set memory_limit='2GB'; set temp_directory='{W}tmp_{scheme}'; attach '{W}stage.duckdb' as s (read_only)")
    c.execute(
        f"""create temp table g as select a.k, coalesce(g.valid_from, date '0001-01-01') f, coalesce(g.valid_to, date '9999-01-01') t, g.geometry w
        from {f"read_parquet({files!r}, union_by_name=true)" if files else f"(select area_id, scheme_code, valid_from, valid_to, unhex(wkb) as geometry from read_parquet('{W}geo.parquet'))"} g join s.area a on a.id=g.area_id::uuid where g.scheme_code=?""",
        [scheme],
    )
    epochs: list[tuple[str, str]] = []
    for day in days:
        mark = c.execute("select md5(string_agg(k || ':' || f, ',' order by k, f)), count(distinct k) from g where f<=?::date and t>?::date", [day, day]).fetchone()
        if mark and mark[0] and 2 <= mark[1] <= FAR and (not epochs or epochs[-1][1] != mark[0]):
            epochs.append((day, mark[0]))
    if len(epochs) > MOST:
        epochs = [epochs[round(i * (len(epochs) - 1) / (MOST - 1))] for i in range(MOST)]
    made = []
    for day, _ in epochs:
        try:
            made.append(draw(c, scheme, day))
        except Exception as e:
            print("FAILED", scheme, day, repr(e)[:200], flush=True)
    return made


def draw(c: duckdb.DuckDBPyConnection, scheme: str, day: str) -> tuple[str, str, int, int] | None:
    rows = c.execute("select k, arg_max(w, f) from g where f<=?::date and t>?::date group by 1 order by 1", [day, day]).fetchall()
    g = shapely.make_valid(shapely.from_wkb([bytes(r[1]) for r in rows]))
    g = np.array([shapely.multipolygons([p for p in shapely.get_parts(shapely.get_parts(x)) if p.geom_type == "Polygon"]) for x in g])
    big = scheme.startswith("us.") and shapely.total_bounds(g)[0] < -150 and shapely.total_bounds(g)[2] > -100
    if big:
        lonlat = shapely.get_coordinates(shapely.point_on_surface(g))
        keep = lonlat[:, 1] > 18.6
        keep &= ~((lonlat[:, 0] > -69) & (lonlat[:, 1] < 20)) & ~((lonlat[:, 0] > 100) & (lonlat[:, 1] < 40))
        rows, g = [r for r, k in zip(rows, keep) if k], g[keep]
        if len(rows) < 2:
            return None
        g = np.array([shapely.multipolygons([p for p in shapely.get_parts(x) if not (-180 <= p.bounds[2] < -160.6 and p.bounds[3] < 31)]) for x in g])
        g = shapely.transform(g, us)
    elif scheme.startswith("world."):
        g = shapely.transform(g, world)
    else:
        lat = float(np.median(shapely.get_coordinates(shapely.centroid(g))[:, 1]))
        g = np.array([affinity.scale(x, math.cos(math.radians(lat)), 1, origin=(0, 0)) for x in g])
    solid = ~shapely.is_empty(g)
    rows, g = [r for r, k in zip(rows, solid) if k], g[solid]
    if len(rows) < 2:
        return None
    x0, y0, x1, y1 = shapely.total_bounds(g)
    tol = min(0.035 * math.sqrt(float(np.median(shapely.area(g)))), max(x1 - x0, y1 - y0) / 900)
    try:
        g = shapely.coverage_simplify(g, tol / 3)
    except shapely.errors.GEOSException:
        g = shapely.simplify(g, tol / 2)
    x0, y0, x1, y1 = shapely.total_bounds(g)
    s = max(2 / tol, 1000 / max(x1 - x0, y1 - y0))
    paths = [path(x, s, x0, y1, tol * tol) for x in g]
    body = json.dumps({"w": math.ceil((x1 - x0) * s), "h": math.ceil((y1 - y0) * s), "k": [r[0] for r in rows], "p": paths}, separators=(",", ":"))
    data = gzip.compress(body.encode(), 9, mtime=0)
    with open(f"{OUT}{scheme}-{day}.gz", "wb") as f:
        f.write(data)
    return scheme, day, len(rows), len(data)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    c = duckdb.connect()
    sets = c.execute(
        f"select distinct scheme_code, coalesce(valid_from, as_of, date '1000-01-01')::varchar from read_parquet({[f for f in glob.glob(R + '*_boundary_set.parquet')]!r}) order by 1,2"
    ).fetchall()
    extra = os.environ["EXTRACTS"].rstrip("/") + "/"
    c.execute(
        f"copy (select * from read_csv('{extra}geo.csv.zst', header=false, max_line_size=200000000, columns={{'area_id':'varchar','scheme_code':'varchar','valid_from':'date','valid_to':'date','wkb':'varchar'}})) to '{W}geo.parquet' (compression zstd, row_group_size 5000)"
    )
    more = {r[0] for r in c.execute(f"select distinct scheme_code from '{W}geo.parquet'").fetchall()}
    sets = sorted({*sets, *c.execute(f"select column0, column1 from read_csv('{extra}geo_days.csv', header=false, all_varchar=true)").fetchall()})
    days: dict[str, list[str]] = {}
    for scheme, day in sets:
        days.setdefault(scheme, []).append(day)
    jobs = [(k, v, glob.glob(f"{R}*_geometry_{k}_*.parquet")) for k, v in days.items() if k not in SKIP and (len(sys.argv) < 2 or k in sys.argv[1:])]
    jobs = [j for j in jobs if (j[2] or j[0] in more) and not glob.glob(f"{OUT}{j[0]}-*.gz")]
    with ProcessPoolExecutor(5) as pool:
        for done in [pool.submit(build, j) for j in jobs]:
            try:
                for r in done.result():
                    if r:
                        print(*r, flush=True)
            except Exception as e:
                print("FAILED", repr(e)[:300], flush=True)
