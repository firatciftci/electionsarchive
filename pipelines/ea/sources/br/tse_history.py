import csv
import hashlib
import io
import json
import multiprocessing
import os
import shutil
import struct
import time
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid5

import httpx
import polars as pl

from ea import package, raw
from ea.changeset import Changeset
from ea.sources.br.identity import namesakes
from ea.sources.br.tse import ANNULLED, COORDINATES, NOT_OPENED, SEATS, UFS, proper
from ea.store import DATA, connect

SOURCE = "br.tse_history"
VERSION = "3"
PARSED = DATA / "parsed" / SOURCE
TSE = "https://cdn.tse.jus.br/estatistica/sead/odsele/"
YEARS = (1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022, 2026)
STATE_SEQUENCES = (2002, 2006)
SAME = {"flavio-dino-de-castro-e-costa|1960-08-18": "flavio-dino-de-castro-e-costa|1968-04-30"}
FILES = {
    (year, kind): f"{TSE}{folder}/{folder}_{year}.zip"
    for year in YEARS
    for kind, folder in (
        ("candidates", "votacao_candidato_munzona"),
        ("parties", "votacao_partido_munzona"),
        ("detail", "detalhe_votacao_munzona"),
        ("roster", "consulta_cand"),
    )
}
POLLING_PLACES = {
    year: f"{TSE}eleitorado_locais_votacao/eleitorado_local_votacao_{year}.zip"
    for year in (2010, 2014, 2018, 2022, 2026)
}
# The polling-place file of a later election that lends its points to the places an election's own file leaves
# without coordinates (see `borrowed_points`).
BORROWED = {2018: 2022}
PLACE = ["municipality", "zone", "place"]
# The suffix of the key of a coalition's runoff alliance; its first-round alliance keeps the coalition's own key.
RUNOFF_ALLIANCE = ":runoff"
SECTION_YEARS = (1998, 2002, 2006, 2010, 2014, 2018, 2026)
SECTIONS = {
    year: {
        key: f"{TSE}votacao_secao/votacao_secao_{year}_{key}.zip" for key in (*(() if year == 1998 else ("BR",)), *UFS)
    }
    for year in SECTION_YEARS
}
SECTION_DETAIL = {year: f"{TSE}detalhe_votacao_secao/detalhe_votacao_secao_{year}.zip" for year in SECTION_YEARS}
SECTION_NAMES = {
    "1": "president",
    "3": "governors",
    "5": "senators",
    "6": "federal deputies",
    "7": "state deputies",
    "8": "district deputies",
}
SECTION_OFFICES = {
    1998: ("3", "5"),
    2002: ("1", "3", "5"),
    2006: ("1", "3", "5"),
    2010: ("1", "3", "5"),
    2014: ("1", "3", "5"),
    2018: ("1", "3", "5"),
    2026: ("1", "3", "5", "6", "7", "8"),
}
COUNTRIES = {
    "BOSNIAEHERZ": "BIH",
    "BRAZZAVILLE": "COG",
    "CINGAPURA": "SGP",
    "COREIA": "KOR",
    "EMIRADOSARABES": "ARE",
    "GUIANAFRANCESA": "FRA",
    "INGLATERRA": "GBR",
    "EDIMBURGO": "GBR",
    "IRLANDA": "IRL",
    "IRA": "IRN",
    "KATMANDU": "NPL",
    "KAZAQUISTAO": "KAZ",
    "KUAITE": "KWT",
    "KUWAIT": "KWT",
    "KENIA": "KEN",
    "NAGOYA": "JPN",
    "REPDOMINICANA": "DOM",
    "REPUBLICADOMINICANA": "DOM",
    "REPUBLICAESLOVACA": "SVK",
    "REPUBLICATCHECA": "CZE",
    "TERRITPALESTINOS": "PSE",
    "TRINIDADTOBAGO": "TTO",
    "PORTORICO": "PRI",
    "DACCA": "BGD",
    "MARSELHA": "FRA",
    "ORLANDO": "USA",
    "ATLANTA": "USA",
    "PYONGYANG": "PRK",
    "SANTAELENADEUAIREN": "VEN",
}
ABROAD_CODES = {
    "29874": "COD",
    "30120": "ITA",
    "30287": "FRA",
    "30457": "NLD",
    "30481": "CHL",
    "30627": "JPN",
    "30848": "CHN",
    "30864": "CHE",
    "30139": "JPN",
    "30236": "JPN",
    "30724": "JPN",
    "99104": "GEO",
    "99139": "ALB",
    "99147": "ATG",
    "99155": "ARG",
    "99171": "IRQ",
    "99180": "BHS",
    "99198": "NGA",
    "99210": "BOL",
    "99236": "BOL",
    "99244": "URY",
    "99252": "VAT",
    "99287": "ZMB",
    "99317": "EST",
    "99325": "ETH",
    "99333": "FRA",
    "99341": "MWI",
    "99350": "MLI",
    "99376": "MMR",
    "99384": "LCA",
    "99406": "SLE",
    "99422": "GUY",
    "99430": "JAM",
    "99473": "BHR",
}
OFFICES = {"1": "president", "3": "governor", "5": "senate", "6": "chamber", "7": "assembly", "8": "assembly"}
ELECTED = ["ELEITO", "ELEITO POR QP", "ELEITO POR MÉDIA", "MÉDIA"]
WITHDRAWN = ["RENÚNCIA", "FALECIDO", "CANCELAMENTO DO PEDIDO", "HOMOLOGAÇÃO DE DESISTÊNCIA", "CANCELADO"]
DROPPED = {
    "2018:1:5:MT": (
        "The electoral court's regenerated files leave out Selma Arruda, elected to one of Mato Grosso's two seats and "
        "removed by the Superior Electoral Court in December 2019; a supplementary election filled her seat in "
        "November 2020. The court's municipal totals leave her votes out; the polling-section results list them, and "
        "they count as annulled votes."
    )
}
SHORTFALL = 50
SENATORS = {1994: 2, 1998: 1, 2002: 2, 2006: 1, 2010: 2, 2014: 1, 2018: 2, 2022: 1, 2026: 2}
SCHEDULED = {2026: date(2026, 10, 25)}
FEED = "https://resultados.tse.jus.br/oficial/ele2026/"
RUNOFFS = {"6258": "1", "6260": "3"}
ASSEMBLIES = {
    "DF": ("Legislative Chamber of the Federal District", "Câmara Legislativa do Distrito Federal"),
}
SOURCE_NOTE = (
    "The electoral court publishes each candidate's and each party's votes by municipality and electoral zone, and "
    "turnout, blank, and null votes for the same units. Its files were regenerated from the final totals, after "
    "later court decisions."
)
GOVERNOR = (
    "A candidate wins in the first round with more than half of the valid votes, not counting blank and null votes. "
    "Otherwise the two leading candidates meet in a second round, and the one with more valid votes wins."
)
SENATE = (
    "Each state elects one or two senators, alternately, for eight-year terms. Voters cast as many votes as there are "
    "seats, and the candidates with the most votes win."
)
QUOTIENT = (
    "Each state elects its deputies at large from open lists. Voters choose a candidate or a party (a legend vote). "
    "Parties may join a coalition, which runs as one list. The electoral quotient is the valid votes divided by the "
    "seats, and only lists that reach it take seats: one per full quotient, then the remaining seats one at a time "
    "to the list with the highest average, its votes divided by its seats plus one. Each list's seats go to its "
    "candidates in order of personal votes. Until 1997, blank votes counted as valid for the quotient."
)
REMAINDERS = (
    "Each state elects its deputies at large from open lists. Voters choose a candidate or a party (a legend vote). "
    "Parties may join a coalition, which runs as one list. The electoral quotient is the valid votes divided by the "
    "seats. Each list gets one seat per full quotient, and the remaining seats go one at a time to the list with the "
    "highest average, its votes divided by its seats plus one; from 2018, lists below the quotient compete for them "
    "too. A list's seats go to its candidates in order of personal votes, and a candidate needs at least 10 percent "
    "of the quotient."
)
ANNULLED_VOTES = (
    "The electoral court did not count this candidate's votes as valid. Its section files list them, but its "
    "municipal and state totals leave them out, so they count here as annulled votes."
)
DISAGREE = {1998: 150}
DISAGREEMENT = (
    "In {municipalities} of this contest's municipalities, the electoral court's polling-section files and its "
    "municipal totals differ by a few votes, mostly between candidates and blank or null votes. Both are shown as the "
    "court published them."
)
EXCESS = (
    "The electoral court's candidate totals here exceed its count of valid nominal votes by {excess} votes. The "
    "difference is votes for candidates who withdrew, died, or were rejected, which the final totals no longer count "
    "as valid."
)


def fetch() -> None:
    for url in [
        *FILES.values(),
        *POLLING_PLACES.values(),
        *(url for year in SECTION_YEARS for url in SECTIONS[year].values()),
        *SECTION_DETAIL.values(),
    ]:
        raw.fetch(SOURCE, url, suffix=".zip")

    def get(path: str) -> bytes:
        for attempt in range(5):
            try:
                response = httpx.get(f"{FEED}{path}", headers={"User-Agent": raw.USER_AGENT}, timeout=60)
                response.raise_for_status()
                return response.content
            except httpx.HTTPError:
                if attempt == 4:
                    raise
                time.sleep(2**attempt)
        raise AssertionError

    for election, cargo in RUNOFFS.items():
        url = f"{FEED}{election}/dados/"
        try:
            raw.cached(SOURCE, url)
            continue
        except LookupError:
            pass
        scope = {row["cdabr"] for row in json.loads(get(f"{election}/dados/br/br-e00{election}-ab.json"))["abr"]}
        config = get(f"{election}/config/mun-e00{election}-cm.json")
        towns = [
            f"{election}/dados/{state['cd']}/{state['cd']}{town['cd']}-c{cargo.zfill(4)}-e00{election}-u.json"
            for state in json.loads(config)["abr"]
            if cargo == "1" or state["cd"] in scope
            for town in state["mu"]
        ]
        retrieved_at = datetime.now(UTC)
        buffer = io.BytesIO()
        with ThreadPoolExecutor(8) as pool, zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(f"config/mun-e00{election}-cm.json", config)
            for path, content in zip(towns, pool.map(get, towns), strict=True):
                archive.writestr(path.split("/", 1)[1], content)
        raw.store(
            SOURCE, url, buffer.getvalue(), suffix=".zip", retrieved_at=retrieved_at, media_type="application/zip"
        )


def scan(year: int, kind: str) -> pl.LazyFrame:
    with zipfile.ZipFile(raw.cached(SOURCE, FILES[(year, kind)]).path) as archive:
        member = next(name for name in archive.namelist() if name.endswith("_BRASIL.csv"))
        with archive.open(member) as source, (PARSED / member).open("w", encoding="utf-8") as target:
            shutil.copyfileobj(io.TextIOWrapper(source, encoding="latin-1"), target, 16 << 20)
    frame = pl.scan_csv(PARSED / member, separator=";", infer_schema=False)
    present = frame.collect_schema().names()
    return frame.with_columns(
        pl.lit(None, pl.String).alias(column) for column in ("NR_FEDERACAO", "NM_FEDERACAO") if column not in present
    )


def describe(frame: pl.LazyFrame, year: int, roster: pl.DataFrame) -> pl.DataFrame:
    contest = pl.concat_str(
        pl.lit(str(year)),
        "NR_TURNO",
        "CD_CARGO",
        pl.when(pl.col("CD_CARGO") == "1").then(pl.lit("BR")).otherwise(pl.col("SG_UF")),
        separator=":",
    )
    return (
        frame.unique(["NR_TURNO", "CD_CARGO", "SG_UF", "SQ_CANDIDATO"])
        .select(
            contest=contest,
            year=pl.lit(year),
            round="NR_TURNO",
            office=pl.col("CD_CARGO").replace_strict(OFFICES),
            uf=pl.when(pl.col("CD_CARGO") == "1").then(pl.lit("BR")).otherwise(pl.col("SG_UF")),
            candidate="SQ_CANDIDATO",
            number="NR_CANDIDATO",
            name=pl.when(~pl.col("NM_SOCIAL_CANDIDATO").str.starts_with("#") & (pl.col("NM_SOCIAL_CANDIDATO") != ""))
            .then(pl.col("NM_SOCIAL_CANDIDATO"))
            .otherwise(pl.col("NM_CANDIDATO")),
            ballot="NM_URNA_CANDIDATO",
            party_number="NR_PARTIDO",
            party_abbreviation=pl.col("SG_PARTIDO").str.strip_chars(),
            party_label="NM_PARTIDO",
            coalition=pl.when(pl.col("TP_AGREMIACAO").str.to_uppercase().is_in(["COLIGAÇÃO", "FEDERAÇÃO"])).then(
                pl.when(pl.col("TP_AGREMIACAO").str.to_uppercase() == "FEDERAÇÃO")
                .then(pl.concat_str(pl.lit(f"{year}:F"), "NR_FEDERACAO"))
                .otherwise(pl.concat_str(pl.lit(str(year)), "SQ_COLIGACAO", separator=":"))
            ),
            coalition_label=pl.when(pl.col("TP_AGREMIACAO").str.to_uppercase() == "FEDERAÇÃO")
            .then(pl.col("NM_FEDERACAO"))
            .otherwise(pl.col("NM_COLIGACAO")),
            coalition_members=pl.col("DS_COMPOSICAO_COLIGACAO").str.replace_all(r"FEDERAÇÃO[^(/]*\(([^)]*)\)", "$1"),
            status="DS_SIT_TOT_TURNO",
            situation="DS_SITUACAO_CANDIDATURA",
        )
        .unique(["contest", "candidate"])
        .collect()
        .join(roster, left_on=["uf", "candidate"], right_on=["SG_UF", "SQ_CANDIDATO"], how="left")
        .with_columns(
            birth=pl.col("DT_NASCIMENTO").str.to_date("%d/%m/%Y", strict=False),
            gender=pl.when(pl.col("DS_GENERO") == "MASCULINO")
            .then(pl.lit("male"))
            .when(pl.col("DS_GENERO") == "FEMININO")
            .then(pl.lit("female")),
            outcome=pl.when(pl.col("status").is_in(ELECTED) & ~pl.col("situation").is_in(WITHDRAWN))
            .then(pl.lit("elected"))
            .when(pl.col("status") == "2º TURNO")
            .then(pl.lit("advanced")),
        )
        .drop("DT_NASCIMENTO", "DS_GENERO", "status", "situation")
    )


def municipal() -> None:
    PARSED.mkdir(parents=True, exist_ok=True)
    frames: dict[str, list[pl.DataFrame]] = {"candidates": [], "votes": [], "legends": [], "detail": [], "places": []}
    for year in YEARS:
        contest = pl.concat_str(
            pl.lit(str(year)),
            "NR_TURNO",
            "CD_CARGO",
            pl.when(pl.col("CD_CARGO") == "1").then(pl.lit("BR")).otherwise(pl.col("SG_UF")),
            separator=":",
        )
        municipality = pl.col("CD_MUNICIPIO").str.zfill(5)
        ordinary = (pl.col("CD_TIPO_ELEICAO") == "2") & pl.col("CD_CARGO").is_in(
            [cargo for cargo in OFFICES if year != 2022 or cargo not in ("1", "6")]
        )

        candidates = scan(year, "candidates").filter(ordinary)
        columns = candidates.collect_schema().names()
        valid = "QT_VOTOS_NOMINAIS_VALIDOS" if "QT_VOTOS_NOMINAIS_VALIDOS" in columns else "QT_VOTOS_NOMINAIS"
        void = (
            pl.col("QT_VOTOS_NOMINAIS").cast(pl.Int64) - pl.col(valid).cast(pl.Int64)
            if valid != "QT_VOTOS_NOMINAIS" and year != 1998
            else pl.lit(0, pl.Int64)
        )
        frames["votes"].append(
            candidates.group_by(contest=contest, municipality=municipality, candidate=pl.col("SQ_CANDIDATO"))
            .agg(valid=pl.col(valid).cast(pl.Int64).sum(), void=void.sum())
            .collect()
        )
        detail = scan(year, "detail").filter(ordinary)
        for frame in (candidates, detail):
            frames["places"].append(
                frame.select(
                    year=pl.lit(year),
                    uf="SG_UF",
                    municipality=municipality,
                    label="NM_MUNICIPIO",
                    day=pl.col("DT_ELEICAO").str.to_date("%d/%m/%Y"),
                )
                .unique(["municipality", "day"])
                .collect()
            )
        roster = (
            scan(year, "roster")
            .select("SG_UF", "SQ_CANDIDATO", "DT_NASCIMENTO", "DS_GENERO")
            .unique(["SG_UF", "SQ_CANDIDATO"])
            .collect()
        )
        frames["candidates"].append(describe(candidates, year, roster))

        parties = scan(year, "parties").filter(ordinary & pl.col("CD_CARGO").is_in(["6", "7", "8"]))
        names = parties.collect_schema().names()
        legend = (
            "QT_TOTAL_VOTOS_LEG_VALIDOS"
            if year == 1998
            else "QT_VOTOS_LEGENDA_VALIDOS"
            if "QT_VOTOS_LEGENDA_VALIDOS" in names
            else "QT_VOTOS_LEGENDA"
        )
        frames["legends"].append(
            parties.group_by(contest=contest, municipality=municipality, party_number=pl.col("NR_PARTIDO"))
            .agg(
                votes=pl.col(legend).cast(pl.Int64).sum(),
                party_abbreviation=pl.col("SG_PARTIDO").str.strip_chars().first(),
                party_label=pl.col("NM_PARTIDO").first(),
                coalition=pl.when(pl.col("TP_AGREMIACAO").str.to_uppercase().is_in(["COLIGAÇÃO", "FEDERAÇÃO"]))
                .then(
                    pl.when(pl.col("TP_AGREMIACAO").str.to_uppercase() == "FEDERAÇÃO")
                    .then(pl.concat_str(pl.lit(f"{year}:F"), "NR_FEDERACAO"))
                    .otherwise(pl.concat_str(pl.lit(str(year)), "SQ_COLIGACAO", separator=":"))
                )
                .first(),
            )
            .collect()
        )
        frames["detail"].append(
            detail.group_by(contest=contest, municipality=municipality)
            .agg(
                registered=pl.col("QT_APTOS").cast(pl.Int64).sum(),
                voters=pl.col("QT_COMPARECIMENTO").cast(pl.Int64).sum(),
                blank=pl.col("QT_VOTOS_BRANCOS").cast(pl.Int64).sum(),
                null=pl.col("QT_VOTOS_NULOS").cast(pl.Int64).sum(),
                nominal=pl.col("QT_VOTOS_NOMINAIS_VALIDOS").cast(pl.Int64).sum(),
            )
            .collect()
        )
        for path in PARSED.glob("*.csv"):
            path.unlink()

    if not frames["candidates"][-1].filter(pl.col("round") == "2").height:
        rows: dict[str, list[dict[str, object]]] = {"votes": [], "detail": [], "places": []}
        for election, cargo in RUNOFFS.items():
            with zipfile.ZipFile(raw.cached(SOURCE, f"{FEED}{election}/dados/").path) as archive:
                labels = {
                    town["cd"]: town["nm"]
                    for state in json.loads(archive.read(f"config/mun-e00{election}-cm.json"))["abr"]
                    for town in state["mu"]
                }
                for member in archive.namelist():
                    if not member.startswith("dados/"):
                        continue
                    town = json.loads(archive.read(member))
                    uf = member.split("/")[1].upper()
                    contest = f"2026:2:{cargo}:{'BR' if cargo == '1' else uf}"
                    municipality = town["cdabr"]
                    if town["tf"] != "s":
                        raise ValueError(f"{member} is not fully counted")
                    for group in town["carg"][0]["agr"]:
                        for party in group["par"]:
                            for candidate in party["cand"]:
                                if candidate["dvt"] != "Válido":
                                    raise ValueError(f"{member}: {candidate['nm']} is {candidate['dvt']}")
                                rows["votes"].append(
                                    {
                                        "contest": contest,
                                        "municipality": municipality,
                                        "candidate": candidate["sqcand"],
                                        "valid": int(candidate["vap"]),
                                        "void": 0,
                                    }
                                )
                    rows["detail"].append(
                        {
                            "contest": contest,
                            "municipality": municipality,
                            "registered": int(town["e"]["te"]),
                            "voters": int(town["e"]["c"]),
                            "blank": int(town["v"]["vb"]),
                            "null": int(town["v"]["tvn"]),
                            "nominal": int(town["v"]["vnom"]),
                        }
                    )
                    rows["places"].append(
                        {
                            "year": 2026,
                            "uf": uf,
                            "municipality": municipality,
                            "label": labels[municipality],
                            "day": SCHEDULED[2026],
                        }
                    )
        for kind, frame_rows in rows.items():
            template = frames[kind][-1]
            frames[kind].append(pl.DataFrame(frame_rows, schema=template.schema))

    candidates = pl.concat(frames["candidates"])
    pending = candidates.filter(
        (pl.col("round") == "1") & (pl.col("outcome") == "advanced") & pl.col("year").is_in(list(SCHEDULED))
    )
    candidates = pl.concat(
        [
            candidates,
            pending.with_columns(
                contest=pl.col("contest").str.replace(r"^(\d+):1:", "$1:2:"), round=pl.lit("2"), outcome=pl.lit(None)
            ).join(candidates, on=["contest", "candidate"], how="anti"),
        ]
    )
    votes = pl.concat(frames["votes"])
    legends = pl.concat(frames["legends"])
    detail = pl.concat(frames["detail"])
    places = pl.concat(frames["places"]).unique(["year", "municipality", "day"])

    totals = votes.group_by("contest", "candidate").agg(pl.col("valid").sum())
    race = pl.col("contest").str.replace(r"^(\d+):\d:", "$1:")
    runoffs = candidates.filter((pl.col("round") == "2") | (pl.col("outcome") == "advanced")).select(race=race).unique()
    rank = pl.col("votes").rank("ordinal", descending=True).over("contest")
    majority = (
        candidates.filter(pl.col("office").is_in(["president", "governor", "senate"]))
        .join(totals, on=["contest", "candidate"], how="left")
        .with_columns(votes=pl.col("valid").fill_null(0), race=race)
        .join(runoffs.with_columns(runoff=pl.lit(True)), on="race", how="left")
        .with_columns(
            derived=pl.when((pl.col("round") == "1") & pl.col("runoff").fill_null(False))
            .then(pl.when(rank <= 2).then(pl.lit("advanced")))
            .when(
                rank <= pl.when(pl.col("office") == "senate").then(pl.col("year").replace_strict(SENATORS)).otherwise(1)
            )
            .then(pl.lit("elected"))
        )
    )
    disputed = majority.filter(
        pl.col("outcome").is_not_null()
        & (pl.col("outcome") != pl.col("derived").fill_null(""))
        & ~pl.col("contest").is_in(list(DROPPED))
        & ~((pl.col("outcome") == "elected") & (pl.col("derived") == "advanced"))
    )
    if disputed.height:
        raise ValueError(f"declared outcomes differ from the vote ranking: {disputed}")
    candidates = (
        candidates.join(
            majority.filter(~pl.col("contest").is_in(list(DROPPED))).select("contest", "candidate", "derived"),
            on=["contest", "candidate"],
            how="left",
        )
        .with_columns(
            outcome=pl.when(
                pl.col("office").is_in(["president", "governor", "senate"]) & ~pl.col("contest").is_in(list(DROPPED))
            )
            .then(pl.col("derived"))
            .otherwise(pl.col("outcome"))
        )
        .drop("derived")
    )

    failures: list[str] = []
    elected = candidates.filter(pl.col("outcome") == "elected")
    for (code,), frame in elected.group_by("contest"):
        year, _, office, uf = str(code).split(":")
        expected = (
            SEATS[uf]
            if office == "6"
            else SENATORS[int(year)]
            if office == "5"
            else None
            if office in ("7", "8")
            else 1
        )
        if expected is not None and frame.height != expected - (str(code) in DROPPED):
            failures.append(f"{code}: {frame.height} elected, expected {expected}")
    for year in YEARS:
        if year == 2022:
            continue
        chamber = elected.filter((pl.col("year") == year) & (pl.col("office") == "chamber")).height
        if chamber != sum(SEATS.values()):
            failures.append(f"{year}: {chamber} deputies elected")
    unknown = votes.join(candidates, on=["contest", "candidate"], how="anti")
    if unknown.height:
        failures.append(f"votes for unknown candidates: {unknown.head(5)}")
    if failures:
        raise ValueError("\n".join(failures))

    excess = (
        votes.group_by("contest")
        .agg(pl.col("valid").sum())
        .join(detail.group_by("contest").agg(pl.col("nominal").sum()), on="contest")
        .select("contest", excess=pl.col("valid") - pl.col("nominal"))
        .filter(pl.col("excess") != 0)
    )
    if excess.filter(pl.col("excess") < 0).height:
        raise ValueError(
            f"candidate totals fall short of the valid nominal votes: {excess.filter(pl.col('excess') < 0)}"
        )

    candidates.write_parquet(PARSED / "candidates.parquet")
    votes.write_parquet(PARSED / "votes.parquet")
    legends.write_parquet(PARSED / "legends.parquet")
    detail.write_parquet(PARSED / "detail.parquet")
    places.write_parquet(PARSED / "places.parquet")
    abroad: list[tuple[int, str, str, str]] = []
    for year, url in POLLING_PLACES.items():
        with zipfile.ZipFile(raw.cached(SOURCE, url).path) as archive:
            member = next(name for name in archive.namelist() if name.endswith(".csv"))
            with archive.open(member) as source:
                reader = csv.DictReader(io.TextIOWrapper(source, encoding="latin-1"), delimiter=";")
                abroad.extend(
                    (year, row["CD_MUNICIPIO"].zfill(5), row["NM_MUNICIPIO"], row["NM_BAIRRO"])
                    for row in reader
                    if row["SG_UF"] == "ZZ"
                )
    pl.DataFrame(abroad, schema=["year", "municipality", "label", "country"], orient="row").unique().write_parquet(
        PARSED / "abroad_places.parquet"
    )
    excess.write_parquet(PARSED / "excess.parquet")


def parse() -> None:
    context = multiprocessing.get_context("spawn")
    for step, args in (
        (municipal, ()),
        *((sections, (year,)) for year in SECTION_YEARS),
    ):
        child = context.Process(target=step, args=args)
        child.start()
        child.join()
        if child.exitcode:
            raise RuntimeError(f"{step.__name__}{args} failed with exit code {child.exitcode}")


def unpack(url: str, suffix: str = ".csv") -> list[Path]:
    paths: list[Path] = []
    with zipfile.ZipFile(raw.cached(SOURCE, url).path) as archive:
        for member in archive.namelist():
            if member.endswith(suffix):
                with archive.open(member) as source, (PARSED / member).open("w", encoding="utf-8") as target:
                    shutil.copyfileobj(io.TextIOWrapper(source, encoding="latin-1"), target, 16 << 20)
                paths.append(PARSED / member)
    return paths


def numbered(year: int, voted: pl.DataFrame) -> pl.DataFrame:
    roster = scan(year, "roster").filter(
        (pl.col("CD_TIPO_ELEICAO") == "2") & pl.col("CD_CARGO").is_in(SECTION_OFFICES[year])
    )
    pairs = (
        roster.select(
            contest=pl.concat_str(
                pl.lit(str(year)),
                "NR_TURNO",
                "CD_CARGO",
                pl.when(pl.col("CD_CARGO") == "1").then(pl.lit("BR")).otherwise(pl.col("SG_UF")),
                separator=":",
            ),
            choice="NR_CANDIDATO",
            sequence="SQ_CANDIDATO",
            replaced=(pl.col("DS_SIT_TOT_TURNO") == "SUBSTITUÍDO")
            | (pl.lit(year == 1998) & (pl.col("DS_SITUACAO_CANDIDATURA") == "INDEFERIDO")),
        )
        .unique()
        .collect()
    )
    pairs = pairs.filter(~pl.col("replaced") | ~pairs.select("contest", "choice").is_duplicated()).drop("replaced")
    known = pl.read_parquet(PARSED / "votes.parquet").select("contest", sequence="candidate").unique()
    pairs = (
        pairs.join(known.with_columns(held=pl.lit(True)), on=["contest", "sequence"], how="left")
        .with_columns(held=pl.col("held").fill_null(False))
        .filter(pl.col("held") | ~pl.col("held").any().over("contest", "choice"))
        .drop("held")
    )
    if year <= 2006:
        offices = list(SECTION_OFFICES[year])
        held = (
            pl.read_parquet(PARSED / "candidates.parquet")
            .filter(
                pl.col("contest").str.starts_with(f"{year}:")
                & pl.col("contest").str.split(":").list.get(2).is_in(offices)
            )
            .select("contest", choice="number", sequence="candidate")
            .join(pairs.select("contest", "choice"), on=["contest", "choice"], how="anti")
            .sort(pl.col("sequence").cast(pl.Int64))
            .unique(["contest", "choice"], keep="last")
        )
        pairs = pl.concat([pairs, held.select(pairs.columns)])
    ambiguous = pairs.filter(pairs.select("contest", "choice").is_duplicated()).join(
        voted, on=["contest", "choice"], how="semi"
    )
    pairs = pairs.unique(["contest", "choice"], keep="first", maintain_order=True)
    if ambiguous.height:
        raise ValueError(f"a number names two candidates in a {year} contest: {ambiguous.head(5)}")
    return pairs


def sections(year: int) -> None:
    municipality = pl.col("CD_MUNICIPIO").str.zfill(5)
    section = pl.concat_str(
        municipality, pl.col("NR_ZONA").cast(pl.Int64), pl.col("NR_SECAO").cast(pl.Int64), separator=":"
    )
    contest = pl.concat_str(
        pl.lit(str(year)),
        "NR_TURNO",
        "CD_CARGO",
        pl.when(pl.col("CD_CARGO") == "1").then(pl.lit("BR")).otherwise(pl.col("SG_UF")),
        separator=":",
    )
    wanted = (pl.col("CD_TIPO_ELEICAO") == "2") & pl.col("CD_CARGO").is_in(SECTION_OFFICES[year])
    parts: list[Path] = []
    for key, url in SECTIONS[year].items():
        for path in unpack(url):
            parts.append(PARSED / f"tally_{year}_{key}.parquet")
            table = pl.scan_csv(path, separator=";", infer_schema=False)
            present = table.collect_schema().names()
            table.filter(wanted).select(
                contest=contest,
                municipality=municipality,
                section=section,
                choice=pl.col("NR_VOTAVEL"),
                candidate=pl.col("SQ_CANDIDATO") if "SQ_CANDIDATO" in present else pl.lit(None, pl.String),
                votes=pl.col("QT_VOTOS").cast(pl.Int64),
            ).sink_parquet(parts[-1])
            path.unlink()
    kind = (
        pl.when(pl.col("choice") == "95")
        .then(pl.lit("blank"))
        .when(pl.col("choice").is_in(["96", "97"]))
        .then(pl.lit("null"))
        .when(pl.col("candidate") == "-3")
        .then(pl.lit("legend"))
        .otherwise(pl.lit("nominal"))
    )
    tally = pl.scan_parquet(parts)
    if tally.select(pl.col("candidate").is_null().all()).collect().item():
        voted = tally.filter(pl.col("votes") > 0).select("contest", "choice").unique().collect(engine="streaming")
        tally = tally.join(numbered(year, voted).lazy(), on=["contest", "choice"], how="left").with_columns(
            candidate=pl.when(pl.col("choice").is_in(["95", "96", "97"]))
            .then(pl.lit("-1"))
            .otherwise(pl.col("sequence"))
        )
    tally = tally.with_columns(kind=kind)
    stray = (
        tally.filter((pl.col("kind") == "nominal") & pl.col("candidate").str.starts_with("-"))
        .select("contest", "choice", "candidate")
        .unique()
        .collect(engine="streaming")
    )
    if stray.height:
        raise ValueError(f"section choices that are neither candidates, legends, blank, nor null: {stray}")
    repeated = (
        tally.group_by("contest", "section", "choice").len().filter(pl.col("len") > 1).collect(engine="streaming")
    )
    if repeated.height:
        raise ValueError(f"a section reports the same choice twice: {repeated.head(5)}")
    counts = {
        "registered": "QT_APTOS",
        "voters": "QT_COMPARECIMENTO",
        "nominal": "QT_VOTOS_NOMINAIS",
        "blank": "QT_VOTOS_BRANCOS",
        "null": "QT_VOTOS_NULOS",
        "legend": "QT_VOTOS_LEGENDA",
        "separate": "QT_VOTOS_ANULADOS_APU_SEP",
    }
    frames: list[pl.DataFrame] = []
    for path in unpack(SECTION_DETAIL[year], "_BRASIL.csv"):
        frame = pl.scan_csv(path, separator=";", infer_schema=False)
        present = frame.collect_schema().names()
        frames.append(
            frame.filter(wanted)
            .select(
                contest=contest,
                uf=pl.col("SG_UF"),
                municipality=municipality,
                label=pl.col("NM_MUNICIPIO"),
                zone=pl.col("NR_ZONA").cast(pl.Int64),
                number=pl.col("NR_SECAO").cast(pl.Int64),
                section=section,
                **{
                    field: pl.col(column).cast(pl.Int64) if column in present else pl.lit(0, pl.Int64)
                    for field, column in counts.items()
                },
                declared=pl.lit(True),
                opened=pl.col("ST_SECAO_INSTALADA") != "Não" if "ST_SECAO_INSTALADA" in present else pl.lit(True),
                annulled=pl.col("ST_SECAO_ANULADA") == "Sim" if "ST_SECAO_ANULADA" in present else pl.lit(False),
            )
            .collect()
        )
        path.unlink()
    sheet = pl.concat(frames)
    if sheet.select("contest", "section").is_duplicated().any():
        raise ValueError("a section's detail repeats")
    keys = ["contest", "section", "kind"]
    summed = tally.group_by(keys).agg(pl.col("votes").sum()).collect(engine="streaming")
    undeclared = (
        summed.group_by("contest", "section")
        .agg(pl.col("votes").sum())
        .join(sheet.select("contest", "section"), on=["contest", "section"], how="anti")
        .with_columns(municipality=pl.col("section").str.split(":").list.get(0))
    )
    if undeclared.height:
        places = sheet.unique("municipality").select("municipality", "uf", "label")
        sheet = pl.concat(
            [
                sheet,
                undeclared.join(places, on="municipality", how="left").select(
                    "contest",
                    "uf",
                    "municipality",
                    "label",
                    zone=pl.col("section").str.split(":").list.get(1).cast(pl.Int64),
                    number=pl.col("section").str.split(":").list.get(2).cast(pl.Int64),
                    section="section",
                    **{field: pl.col("votes") if field == "null" else pl.lit(0, pl.Int64) for field in counts},
                    declared=pl.lit(False),
                    opened=pl.lit(True),
                    annulled=pl.lit(True),
                ),
            ],
            how="vertical_relaxed",
        )

    expected = sheet.with_columns(null=pl.col("null") + pl.col("separate")).unpivot(
        on=["nominal", "blank", "null", "legend"], index=["contest", "section"], variable_name="kind", value_name="sum"
    )
    mismatched = expected.join(summed, on=keys, how="left").filter(pl.col("sum") != pl.col("votes").fill_null(0))
    unmatched = summed.join(expected, on=keys, how="anti")
    scope = list(sheet["contest"].unique())
    legends = pl.read_parquet(PARSED / "legends.parquet")
    pooled = (
        tally.filter(pl.col("kind") == "legend")
        .group_by("contest", "municipality", "choice")
        .agg(pl.col("votes").sum())
        .collect(engine="streaming")
    )
    held = (
        legends.filter(pl.col("contest").is_in(scope))
        .group_by("contest", choice="party_number")
        .agg(municipal=pl.col("votes").sum())
    )
    void_legends = (
        pooled.group_by("contest", "choice")
        .agg(pl.col("votes").sum())
        .join(held, on=["contest", "choice"], how="left")
        .filter(pl.col("municipal").fill_null(0) == 0)
        .select("contest", "choice", void=pl.lit(True))
    )
    unmatched = pl.concat(
        [
            unmatched,
            legends.filter(pl.col("contest").is_in(scope) & (pl.col("votes") > 0))
            .select("contest", "municipality", choice="party_number", municipal="votes")
            .join(
                pooled.join(void_legends, on=["contest", "choice"], how="anti"),
                on=["contest", "municipality", "choice"],
                how="full",
                coalesce=True,
            )
            .filter(pl.col("municipal").fill_null(0) != pl.col("votes").fill_null(0))
            .select("contest", section="municipality", kind="choice", votes=pl.col("votes").fill_null(0)),
        ],
        how="vertical_relaxed",
    )
    absent = void_legends.join(held, on=["contest", "choice"], how="anti")
    if absent.height:
        named = (
            legends.filter(pl.col("contest").str.starts_with(f"{year}:"))
            .unique("party_number")
            .select("party_number", "party_abbreviation", "party_label")
        )
        filler = (
            absent.join(pooled.unique(["contest", "choice"]), on=["contest", "choice"])
            .join(named, left_on="choice", right_on="party_number")
            .select(
                "contest",
                "municipality",
                party_number="choice",
                votes=pl.lit(0, pl.Int64),
                party_abbreviation="party_abbreviation",
                party_label="party_label",
                coalition=pl.lit(None, pl.String),
            )
        )
        if filler.height != absent.height:
            raise ValueError(f"legend votes for parties with no {year} name: {absent}")
        pl.concat([legends, filler]).write_parquet(PARSED / "legends.parquet")
    if mismatched.height or unmatched.height:
        raise ValueError(f"section votes differ from the section details: {mismatched.head(5)} {unmatched.head(5)}")

    votes = pl.scan_parquet(PARSED / "votes.parquet").filter(pl.col("contest").is_in(scope)).collect()
    detail = pl.scan_parquet(PARSED / "detail.parquet").filter(pl.col("contest").is_in(scope)).collect()
    municipal = (
        votes.filter(pl.col("contest").is_in(scope))
        .select("contest", "municipality", "candidate", municipal=pl.col("valid") + pl.col("void"))
        .filter(pl.col("municipal") > 0)
    )
    rolled = (
        tally.filter((pl.col("kind") == "nominal") & pl.col("candidate").is_not_null())
        .group_by("contest", "municipality", "candidate")
        .agg(pl.col("votes").sum())
        .filter(pl.col("votes") > 0)
        .collect(engine="streaming")
    )
    differ = municipal.join(rolled, on=["contest", "municipality", "candidate"], how="full", coalesce=True).filter(
        pl.col("municipal").fill_null(0) != pl.col("votes").fill_null(0)
    )
    measures = ["registered", "voters", "blank", "null"]
    totals = sheet.group_by("contest", "municipality").agg(pl.col(measures).sum())
    missing = (
        rolled.select("contest", "candidate")
        .unique()
        .join(municipal.select("contest", "candidate").unique(), on=["contest", "candidate"], how="anti")
    )
    known = (
        pl.read_parquet(PARSED / "candidates.parquet")
        .filter((pl.col("outcome").fill_null("") != "disqualified") | ~pl.col("contest").is_in(scope))
        .join(missing, on=["contest", "candidate"], how="anti")
    )
    rejected = (
        pl.concat(
            [
                rolled.join(missing, on=["contest", "candidate"], how="semi").select(
                    "contest", "municipality", "votes"
                ),
                tally.filter((pl.col("kind") == "nominal") & pl.col("candidate").is_null())
                .group_by("contest", "municipality")
                .agg(pl.col("votes").sum())
                .collect(engine="streaming"),
            ]
        )
        .group_by("contest", "municipality")
        .agg(rejected=pl.col("votes").sum())
    )
    apart = (
        detail.filter(pl.col("contest").is_in(scope))
        .select("contest", "municipality", *measures)
        .join(totals, on=["contest", "municipality"], how="full", coalesce=True, suffix="_sections")
        .join(rejected, on=["contest", "municipality"], how="left")
        .join(
            undeclared.select("contest", "municipality").unique().with_columns(lacking=pl.lit(True)),
            on=["contest", "municipality"],
            how="left",
        )
        .with_columns(rejected=pl.col("rejected").fill_null(0), lacking=pl.col("lacking").fill_null(False))
        .filter(
            pl.any_horizontal(
                pl.when(pl.col("lacking"))
                .then(pl.col(field).fill_null(-1) < pl.col(f"{field}_sections").fill_null(-1))
                .otherwise(pl.col(field).fill_null(-1) != pl.col(f"{field}_sections").fill_null(-1))
                for field in measures
                if field not in ("null", "registered")
            )
            | ~(pl.col("null") - pl.col("null_sections")).is_between(0, pl.col("rejected"))
            | ~(pl.col("registered") - pl.col("registered_sections")).is_between(
                0, pl.col("registered") if year <= 2006 else SHORTFALL
            )
        )
    )
    differ = differ.join(missing, on=["contest", "candidate"], how="anti")
    shared = (
        pl.read_parquet(PARSED / "candidates.parquet")
        .filter(pl.col("contest").is_in(scope))
        .filter(pl.struct("contest", "number").is_duplicated())
        .select("contest", "candidate")
        .join(rolled.select("contest", "candidate").unique(), on=["contest", "candidate"], how="anti")
    )
    differ = differ.join(shared, on=["contest", "candidate"], how="anti")
    disagreement = pl.concat(
        [
            differ.select("contest", "municipality"),
            apart.select("contest", "municipality"),
        ]
    ).unique()
    if year in DISAGREE and disagreement.height <= DISAGREE[year]:
        disagreement.group_by("contest").agg(municipalities=pl.len()).write_parquet(
            PARSED / f"disagreement_{year}.parquet"
        )
    elif differ.height or apart.height:
        raise ValueError(
            f"section sums differ from the municipal totals: {differ.head(10)} {apart.select('contest', 'municipality', *(pl.col(field) - pl.col(f'{field}_sections') for field in measures)).head(10)}"
        )
    full = scan(year, "roster")
    extra = (
        describe(
            full.filter(
                pl.col("SQ_CANDIDATO").is_in(missing["candidate"].implode())
                & pl.col("CD_CARGO").is_in(SECTION_OFFICES[year])
            ),
            year,
            full.select("SG_UF", "SQ_CANDIDATO", "DT_NASCIMENTO", "DS_GENERO")
            .unique(["SG_UF", "SQ_CANDIDATO"])
            .collect(),
        )
        .join(missing, on=["contest", "candidate"], how="semi")
        .with_columns(outcome=pl.lit("disqualified"))
    )
    for path in PARSED.glob("*.csv"):
        path.unlink()
    if extra.height != missing.height:
        raise ValueError(f"section votes for candidates missing from the roster: {missing}")
    pl.concat([known, extra], how="vertical_relaxed").write_parquet(PARSED / "candidates.parquet")

    void = (
        votes.filter(pl.col("contest").is_in(scope))
        .group_by("contest", "candidate")
        .agg(pl.col("valid").sum(), pl.col("void").sum())
    )
    if void.filter((pl.col("valid") > 0) & (pl.col("void") > 0)).height:
        raise ValueError(f"candidates with both valid and annulled votes: {void}")
    annulled = pl.concat(
        [
            void.filter(pl.col("void") > 0).select("contest", "candidate"),
            missing,
            void_legends.select("contest", candidate="legend:" + pl.col("choice")),
        ]
    ).with_columns(annulled=pl.lit(True))
    values = pl.concat(
        [
            tally.filter(pl.col("votes") > 0)
            .with_columns(
                candidate=pl.when(pl.col("kind") == "legend")
                .then("legend:" + pl.col("choice"))
                .otherwise(pl.col("candidate"))
            )
            .join(annulled.lazy(), on=["contest", "candidate"], how="left")
            .select(
                "contest",
                "section",
                candidate=pl.when(pl.col("kind").is_in(["nominal", "legend"])).then(pl.col("candidate")),
                measure=pl.when(pl.col("kind") == "blank")
                .then(6)
                .when((pl.col("kind") == "null") | pl.col("annulled").fill_null(False) | pl.col("candidate").is_null())
                .then(5)
                .otherwise(1),
                value="votes",
            ),
            sheet.lazy()
            .filter("declared")
            .unpivot(on=["registered", "voters"], index=["contest", "section"])
            .select(
                "contest",
                "section",
                candidate=pl.lit(None, pl.String),
                measure=pl.col("variable").replace_strict({"registered": 2, "voters": 14}),
                value="value",
            ),
        ],
        how="vertical_relaxed",
    ).with_columns(pl.col("measure").cast(pl.Int16))
    values = values.group_by("contest", "section", "candidate", "measure").agg(pl.col("value").sum())

    registry: list[pl.DataFrame] = []
    registry_columns = ["NR_TURNO", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "DS_TIPO_SECAO_AGREGADA", *COORDINATES]
    if year in POLLING_PLACES:
        with zipfile.ZipFile(raw.cached(SOURCE, POLLING_PLACES[year]).path) as archive:
            for member in archive.namelist():
                if member.endswith(".csv"):
                    registry.append(
                        pl.read_csv(
                            io.TextIOWrapper(archive.open(member), encoding="latin-1").read().encode(),
                            separator=";",
                            infer_schema=False,
                            columns=registry_columns,
                        )
                    )
    points = (
        (pl.concat(registry) if registry else pl.DataFrame(schema=dict.fromkeys(registry_columns, pl.String)))
        .filter(pl.col("DS_TIPO_SECAO_AGREGADA") == "Principal")
        .select(
            "NR_TURNO",
            *(pl.col(column).str.replace(",", ".").cast(pl.Float64) for column in COORDINATES),
            section=section,
        )
        .filter(
            pl.col("NR_LATITUDE").is_between(*COORDINATES["NR_LATITUDE"])
            & pl.col("NR_LONGITUDE").is_between(*COORDINATES["NR_LONGITUDE"])
        )
        .sort("NR_TURNO")
        .unique("section", keep="first")
        .select("section", location=pl.format("SRID=4326;POINT({} {})", "NR_LONGITUDE", "NR_LATITUDE"))
    )
    if year in BORROWED:
        lent, _ = borrowed_points(year)
        points = pl.concat(
            [
                points,
                lent.join(points, on="section", how="anti").select(
                    "section", location=pl.format("SRID=4326;POINT({} {})", "longitude", "latitude")
                ),
            ]
        )
    units = (
        sheet.sort("contest")
        .unique("section", keep="first")
        .select("section", "uf", "municipality", "label", "zone", "number")
        .join(points, on="section", how="left")
        .sort("section")
    )
    units.write_parquet(PARSED / f"sections_{year}.parquet")
    values.sink_parquet(PARSED / f"section_values_{year}.parquet")
    for path in parts:
        path.unlink()
    sheet.filter(~pl.col("opened") | pl.col("annulled")).select(
        "contest", "section", "opened", "annulled"
    ).write_parquet(PARSED / f"section_events_{year}.parquet")


def party_key(number: str, abbreviation: str, year: int) -> str:
    return f"{number}:{abbreviation}" + (":1985" if abbreviation == "PL" and year <= 2006 else "")


def slug(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().replace(" ", "-")


def person_keys() -> pl.DataFrame:
    """The person key of each candidacy with a birth date, as `emit` builds it before rekeying namesakes."""
    return (
        pl.read_parquet(PARSED / "candidates.parquet", columns=["contest", "candidate", "name", "birth"])
        .filter(pl.col("birth").is_not_null())
        .unique(["contest", "candidate"])
        .select(
            year=pl.col("contest").str.slice(0, 4).cast(pl.Int32),
            place=pl.col("contest").str.split(":").list.get(3),
            candidate=pl.col("candidate").cast(pl.String),
            key=pl.struct("name", "birth").map_elements(
                lambda row: name_key(row["name"], row["birth"]), return_dtype=pl.String
            ),
        )
    )


def name_key(name: str, birth: date) -> str:
    key = f"{slug(name)}|{birth}"
    return SAME.get(key, key)


def emit() -> Path:
    candidates = pl.read_parquet(PARSED / "candidates.parquet")
    votes = pl.read_parquet(PARSED / "votes.parquet")
    legends = pl.read_parquet(PARSED / "legends.parquet")
    detail = pl.read_parquet(PARSED / "detail.parquet")
    places = pl.read_parquet(PARSED / "places.parquet")
    excess = dict(pl.read_parquet(PARSED / "excess.parquet").iter_rows())
    section_year = int(os.environ.get("BR_SECTION_YEAR", SECTION_YEARS[-1]))
    disagreement = (
        dict(pl.read_parquet(PARSED / f"disagreement_{section_year}.parquet").iter_rows())
        if (PARSED / f"disagreement_{section_year}.parquet").exists()
        else {}
    )
    section_units = pl.read_parquet(PARSED / f"sections_{section_year}.parquet")
    offices = os.environ.get("BR_SECTION_OFFICES", ",".join(SECTION_OFFICES[section_year])).split(",")
    section_values = pl.scan_parquet(PARSED / f"section_values_{section_year}.parquet")
    section_events = pl.read_parquet(PARSED / f"section_events_{section_year}.parquet")
    by_section = {
        contest
        for year in SECTION_YEARS
        for contest in pl.scan_parquet(PARSED / f"section_values_{year}.parquet")
        .select(pl.col("contest").unique())
        .collect()["contest"]
    }
    states = os.environ.get("BR_SECTION_STATES", ",".join(["BR", *UFS])).split(",")
    section_values = section_values.filter(
        pl.col("contest").str.split(":").list.get(2).is_in(offices)
        & pl.col("contest").str.split(":").list.get(3).is_in(states)
    )
    with connect() as conn:
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                f"Brazil's general elections from 1994 to 2026 by municipality, and in {section_year} by polling "
                f"section for {', '.join(SECTION_NAMES[office] for office in offices)}"
            ),
            polity="BR",
        )

        def name(entity: UUID, text: str, lang: str = "pt", kind: str = "official") -> None:
            if entity in cs.minted:
                cs.add("name", entity_id=entity, text=text, lang=lang, kind=kind, is_preferred=kind == "official")

        results: dict[int, UUID] = {}
        for year in YEARS:
            for kind, title, dataset in (
                ("results", f"Resultados - {year}", f"resultados-{year}"),
                ("candidates", f"Candidatos - {year}", f"candidatos-{year}"),
            ):
                source = cs.source("Tribunal Superior Eleitoral", title)
                if kind == "results":
                    results[year] = source
                cs.add(
                    "source",
                    id=source,
                    kind="official_body",
                    publisher="Tribunal Superior Eleitoral",
                    title=title,
                    url=f"https://dadosabertos.tse.jus.br/dataset/{dataset}",
                    license="Creative Commons Attribution",
                    license_url="http://www.opendefinition.org/licenses/cc-by",
                    notes=SOURCE_NOTE if kind == "results" else None,
                )
                for file in ("roster",) if kind == "candidates" else ("candidates", "parties", "detail"):
                    cs.artifact(raw.cached(SOURCE, FILES[(year, file)]), source)
        for url in [
            *SECTIONS[section_year].values(),
            SECTION_DETAIL[section_year],
            *([POLLING_PLACES[section_year]] if section_year in POLLING_PLACES else []),
        ]:
            cs.artifact(raw.cached(SOURCE, url), results[section_year])
        if section_year in BORROWED:
            cs.artifact(raw.cached(SOURCE, POLLING_PLACES[BORROWED[section_year]]), results[BORROWED[section_year]])
        feed = None
        if votes.filter(pl.col("contest").str.starts_with("2026:2:")).height:
            feed = cs.source("Tribunal Superior Eleitoral", "Resultados - 2026, 2º turno")
            cs.add(
                "source",
                id=feed,
                kind="official_body",
                publisher="Tribunal Superior Eleitoral",
                title="Resultados - 2026, 2º turno",
                url="https://resultados.tse.jus.br/oficial/app/index.html",
                license="Creative Commons Attribution",
                notes=(
                    "The electoral court's results service publishes each municipality's final totals for the second "
                    "round, for president and for governor in the states that held a runoff. Its open-data files did "
                    "not yet carry the second round when these were loaded."
                ),
            )
            for election in RUNOFFS:
                cs.artifact(raw.cached(SOURCE, f"{FEED}{election}/dados/"), feed)

        brazil = cs.polity("BR")
        states = {uf: cs.area("br.uf", uf) for uf in UFS}
        labels = {uf: "the Federal District" if uf == "DF" else label for uf, label in UFS.items()}

        president = cs.key("br.office", "president")
        chamber = cs.key("br.body", "chamber-of-deputies")
        senate = cs.key("br.body", "senate")
        if senate in cs.minted:
            cs.add("body", id=senate, polity_id=brazil, kind="upper_house")
            name(senate, "Federal Senate", "en")
            name(senate, "Senado Federal", "pt", "native")
            cs.add("body_size", body_id=senate, seats=81, valid_from=date(1991, 2, 1))
        governors: dict[str, UUID] = {}
        assemblies: dict[str, UUID] = {}
        for uf, label in UFS.items():
            governors[uf] = cs.key("br.office", f"governor:{uf}")
            if governors[uf] in cs.minted:
                cs.add("office", id=governors[uf], polity_id=cs.polity(f"BR-{uf}"), kind="governor")
                name(governors[uf], f"Governor of {labels[uf]}", "en")
            assemblies[uf] = cs.key("br.body", f"assembly:{uf}")
            if assemblies[uf] in cs.minted:
                cs.add("body", id=assemblies[uf], polity_id=cs.polity(f"BR-{uf}"), kind="unicameral")
                english, native = ASSEMBLIES.get(
                    uf, (f"Legislative Assembly of {label}", f"Assembleia Legislativa de {label}")
                )
                name(assemblies[uf], english, "en")
                name(assemblies[uf], native, "pt", "native")

        systems: dict[str, UUID] = {}
        for key, rules, label, methodology in (
            ("presidential-two-round", None, None, None),
            ("chamber-open-list", None, None, None),
            ("governor-two-round", {"formula": "two_round"}, "Brazilian gubernatorial two-round system", GOVERNOR),
            ("senate-plurality", {"formula": "block"}, "Brazilian Senate plurality system", SENATE),
            (
                "open-list-quotient",
                {"formula": "dhondt", "lists": {"order": "open", "vacancy": "next_by_votes"}},
                "Brazilian open-list proportional representation, 1994–2014",
                QUOTIENT,
            ),
            (
                "open-list-2018",
                {"formula": "dhondt", "lists": {"order": "open", "individual": 0.1, "vacancy": "next_by_votes"}},
                "Brazilian open-list proportional representation, 2018",
                REMAINDERS,
            ),
        ):
            systems[key] = cs.key("br.electoral_system", key)
            if systems[key] in cs.minted and rules is not None and label is not None:
                cs.add("electoral_system", id=systems[key], polity_id=brazil, rules=rules, rules_version=1)
                name(systems[key], label, "en")
                cs.add("note", entity_id=systems[key], kind="methodology", body_md=methodology)

        days = places.group_by("year").agg(first=pl.col("day").min(), last=pl.col("day").max())
        held = set(places["day"])
        rounds: dict[str, UUID] = {}
        cycles: dict[int, UUID] = {}
        dates: dict[str, date] = {}
        for year, first, last in days.sort("year").iter_rows():
            last = SCHEDULED.get(year, last)
            cycles[year] = cs.key("br.election", f"{first}:general-elections")
            cs.add(
                "election",
                id=cycles[year],
                polity_id=brazil,
                kind="general",
                date_from=first,
                date_to=last,
                status="held",
            )
            name(cycles[year], f"{year} Brazilian general election", "en")
            name(cycles[year], f"Eleições gerais de {year}", "pt", "native")
            cs.add("slug", path=f"br/{first}-general-elections", entity_id=cycles[year])
            for round, day, ordinal, stage in (("1", first, "first", "general"), ("2", last, "second", "runoff")):
                code = f"{year}:{round}"
                dates[code] = day
                rounds[code] = cs.key("br.election", str(day))
                cs.add(
                    "election",
                    id=rounds[code],
                    polity_id=brazil,
                    parent_id=cycles[year],
                    kind=stage,
                    date_from=day,
                    date_to=day,
                    status="held" if day in held else "scheduled",
                )
                name(rounds[code], f"{year} Brazilian general election, {ordinal} round", "en")
                cs.add("slug", path=f"br/{day}-{stage}", entity_id=rounds[code])

        abroad = pl.col("uf").is_in(["ZZ", "VT"])
        domestic = places.filter(~abroad).sort("year").unique("municipality", keep="last")
        areas = {code: cs.key("br.tse.municipality", code) for code in domestic["municipality"]}
        for code, uf, label in domestic.select("municipality", "uf", "label").iter_rows():
            if areas[code] in cs.minted:
                cs.add("area", id=areas[code], scheme_code="br.municipality")
                cs.add("area_parent", area_id=areas[code], parent_id=states[uf], valid_from=None)
                name(areas[code], proper(label))

        def fold(text: str) -> str:
            return "".join(
                character
                for character in unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
                if character.isalnum()
            )

        world: dict[str, UUID] = {}
        for code, text, area in conn.execute(
            """select ac.code, n.text, a.id from area a join area_code ac on ac.area_id = a.id
               join name n on n.entity_id = a.id where a.scheme_code = 'world.country' and n.lang in ('pt', 'en')
               order by n.lang desc"""
        ).fetchall():
            world.setdefault(fold(text), area)
            world.setdefault(code, area)

        def country_of(text: str) -> UUID | None:
            return world.get(COUNTRIES.get(fold(text), fold(text)))

        countries: dict[str, UUID] = {}
        for code, named in (
            pl.read_parquet(PARSED / "abroad_places.parquet")
            .group_by("municipality")
            .agg(pl.col("country").unique().sort())
            .iter_rows()
        ):
            found = {country for country in map(country_of, named) if country is not None}
            if len(found) > 1:
                raise ValueError(f"abroad municipality {code} sits in several countries: {named}")
            if found:
                countries[code] = found.pop()
        countries |= {code: world[country] for code, country in ABROAD_CODES.items()}
        units: dict[str, str] = {}
        rows: list[dict[str, object]] = []
        for year, code, uf, label in (
            places.unique(["year", "municipality"]).select("year", "municipality", "uf", "label").iter_rows()
        ):
            first, last = dates[f"{year}:1"], dates[f"{year}:2"]
            unit = cs.unit("br.municipality", code, first)
            units[f"{year}:{code}"] = str(unit)
            if uf in ("ZZ", "VT"):
                cs.add("name", entity_id=unit, text=proper(label), lang="pt", kind="official", is_preferred=True)
            country = countries.get(code) or (country_of(label) if uf == "ZZ" else None)
            if country is not None:
                cs.add(
                    "reporting_unit_area",
                    unit_id=unit,
                    area_id=country,
                    valid_from=first,
                    valid_to=last + timedelta(days=1),
                    method="source_code",
                )
            rows.append(
                {
                    "id": str(unit),
                    "polity_id": str(brazil),
                    "scheme_code": "br.municipality",
                    "code": code,
                    "area_relation": "unlocated" if uf in ("ZZ", "VT") else "equals",
                    "area_id": None if uf in ("ZZ", "VT") else str(areas[code]),
                    "kind": "abroad_mission" if uf == "ZZ" else "standard",
                    "valid_from": first,
                    "valid_to": last + timedelta(days=1),
                }
            )
        cs.frame("reporting_unit", pl.DataFrame(rows))
        for code, section in conn.execute(
            """select code, id from reporting_unit
               where scheme_code = 'br.secao' and kind = 'abroad_mission' and valid_from < %s""",
            [dates[f"{section_year}:1"]],
        ).fetchall():
            if code.split(":")[0] in countries:
                cs.add(
                    "reporting_unit_area",
                    unit_id=section,
                    area_id=countries[code.split(":")[0]],
                    valid_from=None,
                    method="source_code",
                )

        opened = dates[f"{section_year}:1"]
        closed = dates[f"{section_year}:2"] + timedelta(days=1)
        section_ids = {code: str(cs.unit("br.secao", code, opened)) for code in section_units["section"]}
        section_id = pl.col("section").replace_strict(section_ids)
        abroad_section = pl.col("uf") == "ZZ"
        unlocated = pl.col("uf").is_in(["ZZ", "VT"])
        cs.frame(
            "reporting_unit",
            section_units.select(
                id=section_id,
                polity_id=pl.lit(str(brazil)),
                scheme_code=pl.lit("br.secao"),
                code="section",
                area_relation=pl.when(unlocated).then(pl.lit("unlocated")).otherwise(pl.lit("within")),
                area_id=pl.when(~unlocated).then(
                    pl.col("municipality").replace_strict(
                        {code: str(area) for code, area in areas.items()}, default=None
                    )
                ),
                location="location",
                kind=pl.when(abroad_section).then(pl.lit("abroad_mission")).otherwise(pl.lit("standard")),
                valid_from=pl.lit(opened),
                valid_to=pl.lit(closed),
            ),
        )
        cs.frame(
            "name",
            section_units.select(
                entity_id=section_id,
                text=pl.format(
                    "{}, zona {}, seção {}",
                    pl.col("label").map_elements(proper, return_dtype=pl.String),
                    "zone",
                    "number",
                ),
                lang=pl.lit("pt"),
                kind=pl.lit("official"),
                is_preferred=pl.lit(True),
            ),
        )
        for code, municipality in section_units.filter(abroad_section).select("section", "municipality").iter_rows():
            if municipality in countries:
                cs.add(
                    "reporting_unit_area",
                    unit_id=UUID(section_ids[code]),
                    area_id=countries[municipality],
                    valid_from=None,
                    method="source_code",
                )
        for code, section_code, annulled in section_events.select("contest", "section", "annulled").iter_rows():
            day = dates[code[:6]]
            cs.add(
                "note",
                entity_id=UUID(section_ids[section_code]),
                kind="caveat",
                body_md=(ANNULLED if annulled else NOT_OPENED).format(day=f"{day.day} {day:%B %Y}"),
            )

        parties: dict[str, UUID] = {}
        by_abbreviation: dict[tuple[int, str], UUID] = {}
        for year, number, abbreviation, label in (
            pl.concat(
                [
                    candidates.select("year", "party_number", "party_abbreviation", "party_label"),
                    legends.select(
                        year=pl.col("contest").str.slice(0, 4).cast(pl.Int32),
                        party_number="party_number",
                        party_abbreviation="party_abbreviation",
                        party_label="party_label",
                    ),
                ],
                how="vertical_relaxed",
            )
            .unique(["year", "party_number", "party_abbreviation"])
            .sort("year", "party_number")
            .iter_rows()
        ):
            key = party_key(number, abbreviation, year)
            if key not in parties:
                parties[key] = cs.key("br.tse.party", key)
                if parties[key] in cs.minted:
                    cs.add("party", id=parties[key], kind="party", polity_id=brazil)
                    name(parties[key], proper(label))
                    name(parties[key], abbreviation, kind="abbreviation")
            by_abbreviation[(year, abbreviation.replace(" ", "").upper())] = parties[key]

        # An alliance belongs to the election of the contests its options stand in, so a coalition that stands in a
        # runoff is two alliances, one for each round, with the same name and parties (`runoff_alliances`).
        alliances: dict[tuple[str, str], UUID] = {}
        runoff = set(
            candidates.filter(pl.col("coalition").is_not_null() & pl.col("contest").str.contains(r"^\d{4}:2:"))[
                "coalition"
            ]
        )
        for coalition, year, label, members in (
            candidates.filter(pl.col("coalition").is_not_null())
            .select("coalition", "year", "coalition_label", "coalition_members")
            .unique("coalition")
            .sort("coalition")
            .iter_rows()
        ):
            for round in ("1", "2") if coalition in runoff else ("1",):
                alliance = alliances[(coalition, round)] = cs.key(
                    f"{SOURCE}.coalition", coalition if round == "1" else f"{coalition}{RUNOFF_ALLIANCE}"
                )
                cs.add("alliance", id=alliance, kind="electoral_alliance", election_id=rounds[f"{year}:{round}"])
                name(alliance, proper(label))
                for member in {part.strip().replace(" ", "").upper() for part in (members or "").split("/")}:
                    if (year, member) in by_abbreviation:
                        cs.add("alliance_member", alliance_id=alliance, party_id=by_abbreviation[(year, member)])

        valid = (
            votes.group_by("contest")
            .agg(pl.col("valid").sum())
            .join(legends.group_by("contest").agg(legend=pl.col("votes").sum()), on="contest", how="left")
            .join(detail.group_by("contest").agg(pl.col("blank").sum()), on="contest", how="left")
        )
        totals = {code: (votes + (legend or 0), blank or 0) for code, votes, legend, blank in valid.iter_rows()}
        slates = (
            pl.concat(
                [
                    candidates.filter(pl.col("office").is_in(["chamber", "assembly"])).select(
                        "contest", "party_number", "party_abbreviation", "coalition"
                    ),
                    legends.select("contest", "party_number", "party_abbreviation", "coalition"),
                ]
            )
            .sort("coalition", nulls_last=True)
            .unique(["contest", "party_number"], keep="first")
        )

        moved = namesakes()
        persons: dict[str, UUID] = {
            f"{slug(text)}|{birth}": entity
            for entity, text, birth in conn.execute(
                """
                select p.id, n.text, p.birth_date from person p
                join external_id x on x.entity_id = p.id and x.scheme = 'br.tse.person'
                join name n on n.entity_id = p.id and n.kind = 'official'
                where p.birth_date is not null and not exists (select from entity_merge m where m.entity_id = p.id)
                """
            ).fetchall()
        }
        held = dict(
            conn.execute(
                """
                select x.value, x.entity_id from external_id x
                where x.scheme = 'br.tse_history.person'
                  and not exists (select from entity_merge m where m.entity_id = x.entity_id)
                """
            ).fetchall()
        )
        for value, entity in held.items():
            target = persons.get(SAME.get(value, value), held.get(SAME.get(value, value)))
            if target is not None and target != entity:
                cs.merge(entity, target)
        spelled = dict(
            candidates.filter(pl.col("birth").is_not_null())
            .with_columns(
                key=pl.concat_str(
                    pl.col("name").map_elements(slug, return_dtype=pl.String),
                    pl.col("birth").cast(pl.String),
                    separator="|",
                ),
                accents=pl.col("name").str.count_matches(r"[^\x00-\x7F]"),
            )
            .group_by("key")
            .agg(pl.col("name").sort_by("accents", "year").last())
            .iter_rows()
        )
        respelled: dict[UUID, tuple[UUID, str]] = {}
        for name_id, entity, value, text in conn.execute(
            """
            select n.id, n.entity_id, x.value, n.text from external_id x
            join name n on n.entity_id = x.entity_id and n.kind = 'official'
            join changeset c on c.id = n.changeset_id and c.pipeline = %s
            where x.scheme = 'br.tse_history.person'
              and not exists (select from entity_merge m where m.entity_id = x.entity_id)
            order by x.value
            """,
            [SOURCE],
        ).fetchall():
            if value in spelled and proper(spelled[value]) != text:
                respelled[name_id] = (entity, proper(spelled[value]))
        for name_id, (entity, text) in respelled.items():
            cs.add("name", id=name_id, entity_id=entity, text=text, lang="pt", kind="official", is_preferred=True)
        options: dict[str, str] = {}
        result_sets: dict[str, str] = {}
        section_sets: dict[str, str] = {}
        contests: dict[str, UUID] = {}
        tallied = set(detail["contest"].unique())
        for code in sorted(candidates["contest"].unique()):
            year, round, cargo, uf = code.split(":")
            office = OFFICES[cargo]
            day = dates[f"{year}:{round}"]
            standing = candidates.filter(pl.col("contest") == code)
            elected = standing.filter(pl.col("outcome") == "elected").height
            label = labels.get(uf, "")
            runoff = f"{year}:2:{cargo}:{uf}" in candidates["contest"]
            suffix = f", {'second' if round == '2' else 'first'} round" if runoff or round == "2" else ""
            stage = "runoff" if round == "2" else "general"
            area = None if uf == "BR" else states[uf]
            place = slug(UFS.get(uf, ""))
            if office == "president":
                key, path, title = f"{day}:president", "president", f"{year} Brazilian presidential election{suffix}"
            elif office == "governor":
                key, path, title = (
                    f"{day}:governor:{uf}",
                    f"governor-{place}",
                    f"{year} gubernatorial election in {label}{suffix}",
                )
            elif office == "senate":
                key, path, title = f"{day}:senate:{uf}", f"senate-{place}", f"{year} Senate election in {label}"
            elif office == "chamber":
                key, path, title = (
                    f"{day}:chamber-of-deputies:{uf}",
                    f"chamber-of-deputies-{place}",
                    f"{year} Chamber of Deputies election in {label}",
                )
            else:
                key, path, title = (
                    f"{day}:assembly:{uf}",
                    f"legislative-{'chamber' if uf == 'DF' else 'assembly'}-{place}",
                    f"{year} Legislative {'Chamber' if uf == 'DF' else 'Assembly'} election in {label}",
                )
            contest = contests[code] = cs.key("br.contest", key)
            magnitude = (
                1 if office in ("president", "governor") else SENATORS[int(year)] if office == "senate" else elected
            )
            override = None
            if office in ("chamber", "assembly") and int(year) in SCHEDULED:
                override = {"threshold": {"percent": 80 / magnitude, "level": "list"}}
            elif office in ("chamber", "assembly") and year not in ("2018", "2022"):
                counted, blank = totals[code]
                share = (counted + blank) / counted if year == "1994" else 1
                override = {"threshold": {"percent": float(f"{100 * share / magnitude:.6f}"), "level": "list"}}
            cs.add(
                "contest",
                id=contest,
                election_id=rounds[f"{year}:{round}"],
                kind={"president": "office", "governor": "office", "senate": "body_seats"}.get(
                    office, "list_allocation"
                ),
                office_id=president if office == "president" else governors[uf] if office == "governor" else None,
                body_id=senate
                if office == "senate"
                else chamber
                if office == "chamber"
                else assemblies[uf]
                if office == "assembly"
                else None,
                district_area_id=area,
                magnitude=magnitude,
                round_number=int(round),
                previous_round_id=contests[f"{year}:1:{cargo}:{uf}"] if round == "2" else None,
                electoral_system_id=systems[
                    "presidential-two-round"
                    if office == "president"
                    else "governor-two-round"
                    if office == "governor"
                    else "senate-plurality"
                    if office == "senate"
                    else "chamber-open-list"
                    if int(year) in SCHEDULED
                    else "open-list-2018"
                    if year in ("2018", "2022")
                    else "open-list-quotient"
                ],
                rules_override=override,
                default_result_kind="counted",
            )
            name(contest, title, "en")
            cs.add("slug", path=f"br/{day}-{stage}/{path}", entity_id=contest)
            if code in excess:
                cs.add("note", entity_id=contest, kind="caveat", body_md=EXCESS.format(excess=f"{excess[code]:,}"))
            if code in DROPPED:
                cs.add("note", entity_id=contest, kind="caveat", body_md=DROPPED[code])
            if code in disagreement:
                cs.add(
                    "note",
                    entity_id=contest,
                    kind="caveat",
                    body_md=DISAGREEMENT.format(municipalities=disagreement[code]),
                )
            result_set = cs.key(f"{SOURCE}.result_set", key) if code in tallied else None
            if result_set is not None:
                cs.add(
                    "result_set",
                    id=result_set,
                    election_id=rounds[f"{year}:{round}"],
                    contest_id=contest,
                    stage="official",
                    kind="counted",
                    status="active",
                    source_id=feed
                    if feed is not None and code.startswith("2026:2:") and code not in by_section
                    else results[int(year)],
                    is_default=True,
                    completeness=1,
                )
            if result_set is not None and result_set in cs.minted:
                result_sets[code] = str(result_set)
            if result_set is not None and code in by_section:
                section_sets[code] = str(result_set)

            lists: dict[str, UUID] = {}
            if office in ("chamber", "assembly"):
                for number, abbreviation, coalition in (
                    slates.filter(pl.col("contest") == code)
                    .select("party_number", "party_abbreviation", "coalition")
                    .sort("party_number")
                    .iter_rows()
                ):
                    party = parties[party_key(number, abbreviation, int(year))]
                    group = coalition or f"{number}:{abbreviation}"
                    if group not in lists:
                        lists[group] = cs.key("br.option", f"{key}:list:{group}")
                        cs.add(
                            "contest_option",
                            id=lists[group],
                            contest_id=contest,
                            kind="list",
                            party_id=None if coalition else party,
                            alliance_id=alliances[(coalition, round)] if coalition else None,
                            ballot_label=abbreviation if coalition is None else None,
                        )
                    legend = cs.key("br.option", f"{key}:legend:{number}")
                    options[f"{code}:legend:{number}"] = str(legend)
                    cs.add(
                        "contest_option",
                        id=legend,
                        contest_id=contest,
                        kind="legend",
                        parent_option_id=lists[group],
                        party_id=party,
                        ballot_label=abbreviation,
                    )
            seats: dict[str, int] = {}
            for row in standing.sort("number").iter_rows(named=True):
                person_key = (
                    f"{slug(row['name'])}|{row['birth']}"
                    if row["birth"] is not None
                    else f"{year}:{uf}:{row['candidate']}"
                    if int(year) in STATE_SEQUENCES
                    else f"{year}:{row['candidate']}"
                )
                person_key = SAME.get(person_key, person_key)
                if row["birth"] is not None:
                    person_key = moved.get((int(year), uf, str(row["candidate"])), person_key)
                if person_key not in persons:
                    persons[person_key] = cs.key(f"{SOURCE}.person", person_key)
                    if persons[person_key] in cs.minted:
                        cs.add(
                            "person",
                            id=persons[person_key],
                            gender=row["gender"],
                            birth_date=row["birth"],
                            birth_precision="day" if row["birth"] is not None else None,
                        )
                        name(persons[person_key], proper(spelled.get(person_key, row["name"])))
                party = parties[party_key(row["party_number"], row["party_abbreviation"], int(year))]
                option = cs.key("br.option", f"{key}:{row['candidate']}")
                options[f"{code}:{row['candidate']}"] = str(option)
                group = row["coalition"] or f"{row['party_number']}:{row['party_abbreviation']}"
                cs.add(
                    "contest_option",
                    id=option,
                    contest_id=contest,
                    kind="ticket" if office in ("president", "governor") else "candidate",
                    parent_option_id=lists.get(group),
                    party_id=party,
                    alliance_id=alliances[(row["coalition"], round)]
                    if row["coalition"] is not None and not lists
                    else None,
                    ballot_label=proper(row["ballot"]),
                )
                cs.add(
                    "candidacy",
                    id=cs.key("br.candidacy", f"{key}:{row['candidate']}"),
                    person_id=persons[person_key],
                    option_id=option,
                    role="list_member" if lists else "head",
                    ballot_name=row["ballot"],
                    member_of_party_id=party,
                )
                if row["outcome"] is not None:
                    cs.add(
                        "outcome",
                        result_set_id=result_set,
                        option_id=option,
                        kind=row["outcome"],
                        notes=ANNULLED_VOTES if row["outcome"] == "disqualified" else None,
                    )
                    if lists and row["outcome"] == "elected":
                        seats[group] = seats.get(group, 0) + 1
            for group, count in seats.items():
                cs.add("outcome", result_set_id=result_set, option_id=lists[group], kind="won", seats=count)

        counted = list(result_sets)
        year = pl.col("contest").str.slice(0, 4)
        unit = (year + ":" + pl.col("municipality")).replace_strict(units)
        common = {"channel": pl.lit(0, pl.Int16), "count_round": pl.lit(0, pl.Int16), "flags": pl.lit(0, pl.Int16)}
        live = pl.col("contest").is_in(counted) & ~pl.col("contest").is_in(list(by_section))
        cs.frame(
            "result_value",
            pl.concat(
                [
                    votes.filter(live)
                    .unpivot(on=["valid", "void"], index=["contest", "municipality", "candidate"])
                    .filter(pl.col("value") > 0)
                    .select(
                        "contest",
                        "municipality",
                        option=pl.col("contest") + ":" + pl.col("candidate"),
                        measure=pl.col("variable").replace_strict({"valid": 1, "void": 5}, return_dtype=pl.Int16),
                        value="value",
                    ),
                    legends.filter(live & (pl.col("votes") > 0)).select(
                        "contest",
                        "municipality",
                        option=pl.col("contest") + ":legend:" + pl.col("party_number"),
                        measure=pl.lit(1, pl.Int16),
                        value="votes",
                    ),
                    detail.filter(live)
                    .unpivot(on=["registered", "voters", "blank", "null"], index=["contest", "municipality"])
                    .select(
                        "contest",
                        "municipality",
                        option=pl.lit(None, pl.String),
                        measure=pl.col("variable").replace_strict(
                            {"registered": 2, "voters": 14, "blank": 6, "null": 5}, return_dtype=pl.Int16
                        ),
                        value="value",
                    ),
                ]
            ).select(
                result_set_id=pl.col("contest").replace_strict(result_sets).cast(pl.Categorical),
                unit_id=unit.cast(pl.Categorical),
                option_id=pl.col("option").replace_strict(options, default=None).cast(pl.Categorical),
                measure="measure",
                value="value",
                **common,
            ),
        )
        cs.frame(
            "result_value",
            section_values.select(
                result_set_id=pl.col("contest").replace_strict(section_sets).cast(pl.Categorical),
                unit_id=section_id.cast(pl.Categorical),
                option_id=pl.when(pl.col("candidate").is_not_null())
                .then(pl.col("contest") + ":" + pl.col("candidate"))
                .replace_strict(options, default=None)
                .cast(pl.Categorical),
                measure="measure",
                value="value",
            )
            .group_by("result_set_id", "unit_id", "option_id", "measure")
            .agg(pl.col("value").sum())
            .with_columns(**common)
            .collect(),
        )
        if section_year in BORROWED:
            cs.add("note", entity_id=cycles[section_year], kind="context", body_md=borrowed_points(section_year)[1])
        return cs.write()


def polling_places(year: int) -> pl.DataFrame:
    """Each section of the year's polling-place file in Brazil, once for each round, with its place's key, its name
    and address folded to letters and digits, and its point where the file gives one within Brazil."""
    columns = [
        "NR_TURNO",
        "SG_UF",
        "CD_MUNICIPIO",
        "NR_ZONA",
        "NR_SECAO",
        "NR_LOCAL_VOTACAO",
        "NM_LOCAL_VOTACAO",
        "DS_ENDERECO",
        "DS_TIPO_SECAO_AGREGADA",
        *COORDINATES,
    ]
    frames: list[pl.DataFrame] = []
    with zipfile.ZipFile(raw.cached(SOURCE, POLLING_PLACES[year]).path) as archive:
        for member in archive.namelist():
            if member.endswith(".csv"):
                frames.append(
                    pl.read_csv(
                        io.TextIOWrapper(archive.open(member), encoding="latin-1").read().encode(),
                        separator=";",
                        infer_schema=False,
                        columns=columns,
                    )
                )

    def folded(column: str) -> pl.Expr:
        return pl.col(column).str.normalize("NFKD").str.to_uppercase().str.replace_all(r"[^A-Z0-9]", "")

    return (
        pl.concat(frames)
        .filter(pl.col("SG_UF") != "ZZ")
        .select(
            round=pl.col("NR_TURNO").cast(pl.Int64),
            municipality=pl.col("CD_MUNICIPIO").str.zfill(5),
            zone=pl.col("NR_ZONA").cast(pl.Int64),
            number=pl.col("NR_SECAO").cast(pl.Int64),
            place=pl.col("NR_LOCAL_VOTACAO").cast(pl.Int64),
            principal=pl.col("DS_TIPO_SECAO_AGREGADA") == "Principal",
            name=folded("NM_LOCAL_VOTACAO"),
            address=folded("DS_ENDERECO"),
            latitude=pl.col("NR_LATITUDE").str.replace(",", ".").cast(pl.Float64),
            longitude=pl.col("NR_LONGITUDE").str.replace(",", ".").cast(pl.Float64),
        )
        .with_columns(
            section=pl.concat_str("municipality", "zone", "number", separator=":"),
            located=pl.col("latitude").is_between(*COORDINATES["NR_LATITUDE"])
            & pl.col("longitude").is_between(*COORDINATES["NR_LONGITUDE"]),
        )
    )


def borrowed_points(year: int) -> tuple[pl.DataFrame, str]:
    """The points a later polling-place file lends to the sections of the places the year's own file leaves without
    coordinates, and a note saying so.

    The electoral court's 2018 file gives no coordinates (-1) for about a fifth of its polling places. A place keeps
    its number within its municipality and zone from one election to the next, so where the 2022 file lists the same
    number there under the same name and the same address, with a single point, each of the place's 2018 sections takes
    that point. Of the 2018 places that do have coordinates and match a 2022 place this way, 99 percent lie within
    200 meters of the 2022 point. As the parse does, a section the file locates in either round keeps its own point,
    so a section takes a lent point only when the file gives it none in either round. A section's place is its
    first-round place."""
    rows = polling_places(year).filter("principal")
    anywhere = rows.filter("located").select("section").unique()
    own = rows.filter(pl.col("round") == 1)
    if own["section"].is_duplicated().any():
        raise ValueError(f"{year}: a section lies in two polling places")
    places = own.group_by(PLACE).agg(
        pl.col("located").any(),
        pl.col("located").all().alias("whole"),
        pl.col("name").first(),
        pl.col("address").first(),
        pl.col("name").n_unique().alias("names"),
        pl.col("address").n_unique().alias("addresses"),
    )
    if places.filter(pl.col("located") != pl.col("whole")).height:
        raise ValueError(f"{year}: a polling place has sections with and without coordinates")
    own = own.join(anywhere, on="section", how="anti")
    lender = (
        polling_places(BORROWED[year])
        .filter("located")
        .group_by(PLACE)
        .agg(
            pl.col("name").first(),
            pl.col("address").first(),
            pl.col("latitude").first(),
            pl.col("longitude").first(),
            single=(pl.col("name").n_unique() == 1)
            & (pl.col("address").n_unique() == 1)
            & (pl.struct("latitude", "longitude").n_unique() == 1),
        )
        .filter("single")
    )
    matched = (
        places.filter(~pl.col("located") & (pl.col("names") == 1) & (pl.col("addresses") == 1))
        .join(lender, on=[*PLACE, "name", "address"])
        .select(*PLACE, "latitude", "longitude")
    )
    sections = own.select("section", *PLACE).join(matched, on=PLACE).select("section", "longitude", "latitude")
    unlocated = places.filter(~pl.col("located"))
    note = (
        f"The electoral court's {year} polling-place file gives no coordinates for {unlocated.height:,} of its "
        f"{places.height:,} polling places in Brazil, which hold {own.height:,} sections the file does not locate in "
        f"either round. {matched.height:,} of these places appear in its {BORROWED[year]} file under the same number in the same "
        f"municipality and zone, with the same name and address, so their {sections.height:,} sections are mapped at "
        f"the {BORROWED[year]} place's point. The other sections have no point."
    )
    return sections, note


# Only findings that the electoral court's own figures cause may be accepted.
ACCEPTED = {
    "accounting.turnout": "as the electoral court's polling-section files give them: in 250 sections in the first "
    "round of 1998, 73 in its runoff, and one in the 2002 runoff, the turnout the file gives for the section exceeds "
    "its registered electorate, by at most 370 voters",
}
KEY = f"{SOURCE}/all"
SUMMARY = "Brazil's general elections from 1994 to 2026 by municipality and electoral zone, and by polling section"


def point(longitude: float, latitude: float) -> str:
    """A point as the database gives it back: upper-case hex EWKB with SRID 4326."""
    return struct.pack("<BIIdd", 1, 0x20000001, 4326, longitude, latitude).hex().upper()


def coordinates(location: str) -> tuple[float, float]:
    order, kind, srid, longitude, latitude = struct.unpack("<BIIdd", bytes.fromhex(location))
    if (order, kind, srid) != (1, 0x20000001, 4326):
        raise ValueError(f"{location} is not a little-endian point with SRID 4326")
    return longitude, latitude


def derived_id(table: str, row: dict[str, object]) -> str:
    """The id apply gives a note row: an md5 of the table, the pipeline, and each column's text."""
    parts = [table, SOURCE]
    for column in sorted(row):
        value = row[column]
        parts += [column, chr(30) if value is None else str(value).lower() if isinstance(value, bool) else str(value)]
    digest = hashlib.md5(chr(31).join(parts).encode()).hexdigest()
    return str(UUID(f"{digest[:12]}8{digest[13:16]}8{digest[17:]}"))


def runoff_alliances(out: Path, counts: dict[str, int]) -> None:
    """Give each alliance the election of the contests its options stand in, as the emit now does. The changeset
    path tied a coalition to the year's general election and let its first-round and runoff options share it, though
    those contests belong to the two round elections. Each alliance now belongs to the first round, and a coalition
    that stands in a runoff gets a second alliance there, keyed by the coalition's key and `RUNOFF_ALLIANCE`, with the
    same names and parties, which its runoff options join. The rounds and contests another pipeline holds (those of
    2022) come from the database."""
    scheme = f"{SOURCE}.coalition"
    alliances = pl.read_parquet(out / "alliance.parquet")
    members = pl.read_parquet(out / "alliance_member.parquet")
    options = pl.read_parquet(out / "contest_option.parquet")
    names = pl.read_parquet(out / "name.parquet")
    keys = pl.read_parquet(out / "external_id.parquet")
    elections = pl.read_parquet(out / "election.parquet").select("id", "parent_id", "kind")
    contests = pl.read_parquet(out / "contest.parquet").select(contest_id="id", contest_election="election_id")
    coalitions = keys.filter(pl.col("scheme") == scheme).select(id="entity_id", value="value")
    if coalitions["id"].is_duplicated().any() or alliances.join(coalitions, on="id", how="anti").height:
        raise ValueError(f"{KEY}: an alliance has no single {scheme} key")
    cycles = sorted(set(alliances["election_id"]) - set(elections["id"]))
    absent = sorted(set(options["contest_id"]) - set(contests["contest_id"]))
    with connect() as conn:
        held = conn.execute(
            "select id::text, parent_id::text, kind::text from election where parent_id::text = any(%s)", [cycles]
        ).fetchall()
        standing = conn.execute(
            "select id::text, election_id::text from contest where id::text = any(%s)", [absent]
        ).fetchall()
    if len(standing) != len(absent):
        raise ValueError(f"{KEY}: {len(absent) - len(standing):,} contests of its options are nowhere")
    elections = pl.concat(
        [elections, pl.DataFrame(held, schema=elections.schema, orient="row")], how="vertical_relaxed"
    )
    contests = pl.concat([contests, pl.DataFrame(standing, schema=contests.schema, orient="row")])
    rounds = elections.filter(pl.col("parent_id").is_not_null()).select(
        cycle="parent_id", round_election="id", stage="kind"
    )
    if rounds.select("cycle", "stage").is_duplicated().any():
        raise ValueError(f"{KEY}: a general election has two rounds of one kind")
    first = rounds.filter(pl.col("stage") == "general").select("cycle", first="round_election")
    second = rounds.filter(pl.col("stage") == "runoff").select("cycle", second="round_election")
    alliances = alliances.join(first, left_on="election_id", right_on="cycle", how="left").join(
        second, left_on="election_id", right_on="cycle", how="left"
    )
    if alliances["first"].null_count():
        raise ValueError(f"{KEY}: an alliance belongs to no election with a first round")
    used = (
        options.filter(pl.col("alliance_id").is_not_null())
        .join(contests, on="contest_id", how="left")
        .join(alliances.select(alliance_id="id", first="first", second="second"), on="alliance_id", how="left")
    )
    stray = used.filter(
        (pl.col("contest_election") != pl.col("first")) & pl.col("contest_election").ne_missing(pl.col("second"))
    )
    if stray.height:
        raise ValueError(f"{KEY}: {stray.height:,} options join an alliance of another general election: {stray}")
    runoff = (
        used.filter(pl.col("contest_election") == pl.col("second"))
        .select(id="alliance_id")
        .unique()
        .join(alliances.select("id", "kind", "second"), on="id")
        .join(coalitions, on="id")
        .with_columns(
            new=pl.col("value").map_elements(
                lambda value: str(uuid5(package.NAMESPACE, f"external_id:{scheme}\x1f{value}{RUNOFF_ALLIANCE}")),
                return_dtype=pl.String,
            )
        )
    )
    if runoff["new"].is_in(keys["entity_id"].implode()).any():
        raise ValueError(f"{KEY}: a runoff alliance's id is taken")
    renamed = dict(runoff.select("id", "new").iter_rows())
    # A runoff alliance's names are its first-round alliance's, each with an id derived from its own columns.
    columns = [column for column in names.columns if column != "id"]
    copied = (
        names.filter(pl.col("entity_id").is_in(list(renamed)))
        .with_columns(entity_id=pl.col("entity_id").replace_strict(renamed))
        .with_columns(id=pl.struct(columns).map_elements(lambda row: derived_id("name", row), return_dtype=pl.String))
    )
    if copied["id"].is_in(names["id"].implode()).any() or copied["id"].is_duplicated().any():
        raise ValueError(f"{KEY}: a runoff alliance's name id is taken")
    tables = {
        "alliance": pl.concat(
            [
                alliances.select("id", "kind", election_id="first"),
                runoff.select(id="new", kind="kind", election_id="second"),
            ]
        ),
        "alliance_member": pl.concat(
            [
                members,
                members.filter(pl.col("alliance_id").is_in(list(renamed))).with_columns(
                    alliance_id=pl.col("alliance_id").replace_strict(renamed)
                ),
            ]
        ),
        "contest_option": options.join(contests, on="contest_id", how="left")
        .join(alliances.select(alliance_id="id", second="second"), on="alliance_id", how="left")
        .with_columns(
            alliance_id=pl.when(pl.col("contest_election") == pl.col("second"))
            .then(pl.col("alliance_id").replace_strict(renamed, default=None))
            .otherwise("alliance_id")
        )
        .select(options.columns),
        "name": pl.concat([names, copied.select(names.columns)]),
        "external_id": pl.concat(
            [
                keys,
                runoff.select(entity_id="new", scheme=pl.lit(scheme), value=pl.col("value") + RUNOFF_ALLIANCE).select(
                    keys.columns
                ),
            ]
        ),
    }
    if tables["contest_option"]["alliance_id"].null_count() != options["alliance_id"].null_count():
        raise ValueError(f"{KEY}: a runoff option lost its alliance")
    for table, frame in tables.items():
        frame.write_parquet(out / f"{table}.parquet", statistics=False)
        counts[table] = frame.height
    moved = tables["contest_option"].filter(pl.col("alliance_id").is_in(list(renamed.values()))).height
    print(
        f"{KEY}: {alliances.height:,} alliances move to their first rounds; {runoff.height:,} coalitions get a runoff "
        f"alliance, which {moved:,} runoff options join",
        flush=True,
    )


def package_from_export(exported: Path | None = None) -> Path:
    """Build br.tse_history/all from the archive's published rows (`ea package export`) with the two changes the emit
    now makes to them: the 2018 polling sections whose places the 2018 polling-place file leaves without coordinates
    take the point of the same place in the 2022 file (`borrowed_points`), with a note on the 2018 election; and each
    alliance belongs to the round its options stand in (`runoff_alliances`). It reads only the two polling-place
    files, so it runs where the section results are not cached. `exported` names a copy of an earlier export to
    start from instead of exporting again, which takes most of an hour."""
    if exported is None:
        out = package.export(SOURCE)
    else:
        out = package.folder(KEY) / "build"
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(exported, out)
        if json.loads((out / "package.json").read_text())["summary"] != f"{SOURCE}, exported from the changeset path":
            raise ValueError(f"{exported} is not an export of {SOURCE}")
    manifest = json.loads((out / "package.json").read_text())
    before = {code: n for code, n, _ in package.check(out)}
    counts = dict(manifest["tables"])
    units = pl.read_parquet(out / "reporting_unit.parquet")
    if "location" not in units.columns:
        raise ValueError(f"{KEY}: the export carries no unit points")
    new_artifacts: list[dict[str, object]] = []
    notes = pl.read_parquet(out / "note.parquet")
    keys = pl.read_parquet(out / "external_id.parquet")
    sources = pl.read_parquet(out / "source.parquet")
    for year, lender in BORROWED.items():
        opened = units.filter(
            (pl.col("scheme_code") == "br.secao")
            & (pl.col("valid_from").dt.year() == year)
            & (pl.col("kind") != "abroad_mission")
        )
        if opened["valid_from"].n_unique() != 1:
            raise ValueError(f"{KEY}: the {year} sections open on {sorted(opened['valid_from'].unique())}")
        # Every point the export holds for the year's sections is the one the year's own file gives, so the sections
        # left without one are those whose places the file leaves without coordinates.
        own = (
            polling_places(year)
            .filter(pl.col("principal") & pl.col("located"))
            .sort("round")
            .unique("section", keep="first", maintain_order=True)
            .select("section", "longitude", "latitude")
        )
        stored = pl.DataFrame(
            [
                (code, *(coordinates(location) if location is not None else (None, None)))
                for code, location in opened.select("code", "location").iter_rows()
            ],
            schema={"section": pl.String, "stored_longitude": pl.Float64, "stored_latitude": pl.Float64},
            orient="row",
        )
        differ = stored.join(own, on="section", how="left").filter(
            pl.col("stored_longitude").ne_missing(pl.col("longitude"))
            | pl.col("stored_latitude").ne_missing(pl.col("latitude"))
        )
        if differ.height:
            raise ValueError(f"{KEY}: {differ.height:,} {year} section points differ from the {year} file: {differ}")
        lent, note = borrowed_points(year)
        fill = lent.join(opened.select(section="code", id="id"), on="section")
        if fill.height != lent.height:
            raise ValueError(f"{KEY}: {lent.height - fill.height:,} sections with a {lender} point have no {year} unit")
        if opened.filter(pl.col("code").is_in(fill["section"].implode()) & pl.col("location").is_not_null()).height:
            raise ValueError(f"{KEY}: a {year} section to take a {lender} point already has one")
        points = {id: point(longitude, latitude) for _, longitude, latitude, id in fill.iter_rows()}
        units = units.with_columns(
            location=pl.col("id").replace_strict(points, default=pl.col("location"), return_dtype=pl.String)
        )
        print(f"{KEY}: {len(points):,} {year} sections take a point from the {lender} polling-place file", flush=True)
        election = keys.filter(
            (pl.col("scheme") == "br.election") & (pl.col("value") == f"{opened['valid_from'][0]}:general-elections")
        )["entity_id"]
        if election.len() != 1:
            raise ValueError(f"{KEY}: no single {year} general election")
        row: dict[str, object] = {"entity_id": election[0], "kind": "context", "body_md": note}
        notes = pl.concat(
            [notes, pl.DataFrame([{"id": derived_id("note", row), **row, "lang": None}], schema=notes.schema)]
        )
        results = sources.filter(pl.col("title") == f"Resultados - {lender}")["id"]
        if results.len() != 1:
            raise ValueError(f"{KEY}: no single Resultados - {lender} source")
        # The lender's file is cited under its own year's results, as each year's polling-place file is.
        artifact = raw.cached(SOURCE, POLLING_PLACES[lender])
        new_artifacts.append(
            {
                "id": str(uuid5(package.NAMESPACE, f"source_artifact\x1f{results[0]}\x1f{artifact.storage_key}")),
                "source_id": results[0],
                "url": artifact.url,
                "sha256": artifact.sha256,
                "retrieved_at": artifact.retrieved_at,
                "storage_key": artifact.storage_key,
                "media_type": artifact.media_type,
                "bytes": artifact.bytes,
            }
        )
    runoff_alliances(out, counts)
    units.write_parquet(out / "reporting_unit.parquet", statistics=False)
    notes.write_parquet(out / "note.parquet", statistics=False)
    counts["note"] = notes.height
    file = out / "source_artifact.parquet"
    artifacts = pl.read_parquet(file)
    staged = pl.DataFrame(new_artifacts, schema=artifacts.schema).join(artifacts.select("id"), on="id", how="anti")
    artifacts = pl.concat([artifacts, staged])
    artifacts.write_parquet(file, statistics=False)
    counts["source_artifact"] = artifacts.height
    # The cited files are the ones these rows read: the two polling-place files. The adopted changesets cite only
    # their own parquets, which the package's rows replace.
    read = artifacts.filter(
        pl.col("url").is_in([POLLING_PLACES[year] for pair in BORROWED.items() for year in pair])
        & pl.col("storage_key").str.starts_with(f"raw/{SOURCE}/")
    )
    with connect() as conn:
        cited = package._cited(conn, package._adopted(conn, SOURCE)[1], read)
    built = package._seal(KEY, SOURCE, SUMMARY, out, counts, manifest["adopts"], cited, None)
    after = {code: n for code, n, _ in package.check(out)}
    fixed = {code: n for code, n in before.items() if code != "fact.alliance_election"}
    if after != fixed:
        raise ValueError(f"{KEY}: the changes move the check findings from {before} to {after}")
    refused = sorted(code for code in after if not code.startswith(("accounting.", "outcomes.")))
    if refused:
        raise ValueError(f"{KEY}: findings no package may accept: {refused}")
    built["accepted"] = {code: ACCEPTED[code] for code in after}
    (out / "package.json").write_text(json.dumps(built, indent=1) + "\n")
    return out
