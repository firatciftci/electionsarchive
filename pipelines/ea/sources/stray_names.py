from pathlib import Path

from ea import names
from ea.changeset import Changeset
from ea.store import connect

SOURCE = "stray_names"
VERSION = "10"
FUSION = "a fusion ballot line, kept on the option's ballot label; merging the label into the party carried it over"
DROPS = [
    ("us", "Republican Party", "Republican/Democratic", FUSION),
    ("us", "Republican Party", "Democratic and Republican", FUSION),
    ("us", "Republican Party", "Republican (Write-In)", FUSION),
]
PERSON_NAMES = [
    (
        "01a13fb6-eb6e-74dc-99cc-2a94045ac96f",
        "Parti Rhinocéros Party",
        "the party's English and French names were joined; each is now its own name",
    ),
    (
        "01a13c0c-c7c6-700f-98ec-39090d2d9638",
        "2023 Turkish presidential runoff",
        "the runoff election is named second round, as France and Brazil are",
    ),
    (
        "01a13c0c-c7ca-71cd-8444-76c36286aee3",
        "2023 Turkish presidential election, runoff",
        "the runoff contest is named second round, as France and Brazil are",
    ),
    (
        "5454d003-f584-5e5c-8fcb-a356a9b69faa",
        "Cellucci",
        "a short name derived from the wrong surname before the person's names were repaired",
    ),
    (
        "3e625f6e-1b10-517f-a021-9386a01635fa",
        "Marshall J.P./.",
        "a stray slash and period from the source's name field, kept beside the repaired name",
    ),
    (
        "ae09ec56-1de6-5c5b-8bb6-4c87a5ebd43b",
        "Margaret Sandra (<i>no surname</i>)",
        "the source's markup note kept as part of the name, beside the repaired name",
    ),
    ("c121ae31-3594-5b7b-8e3d-00c50773f615", "W/I", "the write-in ballot label derived as a short name"),
]
RENAMES = [
    (
        "3288b3ba-c33b-594d-a618-3a6afebef543",
        "Kreisstomkins",
        "Kreiss-Tomkins",
        "Klarner's data dropped the hyphen from the surname",
    ),
]
PEOPLE = [
    (
        "us.thea.person",
        r"%[a-z]+<| (Dr|Col|Gen|Capt|Maj|Major|Judge|Rev|Hon) [^ ]+$|^(Dr|Col|Gen|Capt|Maj|Rev|Hon) ",
        "THEA's honorific (printed as %dr< or in parentheses) read as part of the name",
    ),
    ("us.klarner.person", r"^([A-Z][a-z]+) \1 ", "Klarner's middle name copied into the first-name field"),
]


def emit() -> Path:
    with connect() as conn:
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary="Drop or repair names that are wrong on their entity, keeping the entity",
            polity=None,
            kind="correction",
        )
        for root, preferred, text, reason in DROPS:
            found = conn.execute(
                """select d.id, d.entity_id from name d
                   join name p on p.entity_id = d.entity_id and p.is_preferred
                   join party y on y.id = d.entity_id
                   join slug s on s.entity_id = y.polity_id and s.is_current
                   where d.text = %s and p.text = %s and s.path = %s and not d.is_preferred""",
                [text, preferred, root],
            ).fetchall()
            for name, entity in found:
                cs.add("name_drop", name_id=name, entity_id=entity, text=text, reason=reason)
                print(f"{root} {preferred}: {text}")
        for entity, text, reason in PERSON_NAMES:
            for (name,) in conn.execute(
                "select id from name where entity_id = %s and text = %s and kind = 'official' and not is_preferred",
                [entity, text],
            ).fetchall():
                cs.add("name_drop", name_id=name, entity_id=entity, text=text, reason=reason)
                print(f"person {entity}: {text}")
        for entity, old, new, reason in RENAMES:
            for name, text, lang, kind, preferred in conn.execute(
                "select id, text, lang, kind, is_preferred from name where entity_id = %s and text like %s",
                [entity, f"%{old}%"],
            ).fetchall():
                cs.add("name_drop", name_id=name, entity_id=entity, text=text, reason=reason)
                cs.add(
                    "name",
                    entity_id=entity,
                    text=text.replace(old, new),
                    lang=lang,
                    kind=kind,
                    is_preferred=preferred,
                )
                print(f"person {entity}: {text}")
        for scheme, pattern, reason in PEOPLE:
            for name, entity, text in conn.execute(
                """select distinct d.id, d.entity_id, d.text from name d
                   join changeset c on c.id = d.changeset_id and c.pipeline = %s
                   join name p on p.entity_id = d.entity_id and p.is_preferred
                   where d.text ~ %s and p.text !~ %s and not d.is_preferred
                     and exists (select from external_id x where x.entity_id = d.entity_id and x.scheme = %s)""",
                [scheme.rsplit(".", 1)[0], pattern, pattern, scheme],
            ).fetchall():
                cs.add("name_drop", name_id=name, entity_id=entity, text=text, reason=reason)
                print(f"{scheme}: {text}")
        for name, entity, text in conn.execute(
            r"""select distinct a.id, a.entity_id, a.text from name a
               join name b on b.entity_id = a.entity_id and b.kind = 'official' and b.lang = a.lang
                 and b.text ~ '[^\x01-\x7f]'
               join person p on p.id = a.entity_id
               where a.kind = 'official' and not a.is_preferred and a.text !~ '[^\x01-\x7f]'
                 and a.text = unaccent(b.text)"""
        ).fetchall():
            cs.add(
                "name_drop",
                name_id=name,
                entity_id=entity,
                text=text,
                reason="the same name with its accents stripped, beside the accented name",
            )
        for name, entity, text, lang, kind, twin in conn.execute(
            r"""select a.id, a.entity_id, a.text, a.lang, a.kind,
                 exists (select from name b where b.entity_id = a.entity_id and b.lang = a.lang
                   and b.text = btrim(a.text)) from name a
               where a.text ~ '^\s|\s$' and not a.is_preferred"""
        ).fetchall():
            cs.add(
                "name_drop",
                name_id=name,
                entity_id=entity,
                text=text,
                reason="the name with a leading or trailing space, kept without it",
            )
            if not twin:
                cs.add("name", entity_id=entity, text=text.strip(), lang=lang, kind=kind, is_preferred=False)
        for name, entity, text, lang, kind, preferred, written in conn.execute(
            r"""select distinct on (n.id) n.id, n.entity_id, n.text, n.lang, n.kind, n.is_preferred, w.text from name n
               join changeset c on c.id = n.changeset_id and not c.scope ? 'package'
               join person p on p.id = n.entity_id
               join name w on w.entity_id = n.entity_id and w.text ~ '(^|\s)NULL(\s|$)' and lower(w.text) = lower(n.text)
               where not exists (select from entity_merge m where m.entity_id = n.entity_id)
               order by n.id, w.text = n.text desc"""
        ).fetchall():
            if not names.null_placeholder(written) or not (fixed := names.drop_null(written)):
                continue
            cs.add(
                "name_drop",
                name_id=name,
                entity_id=entity,
                text=text,
                reason="the source's NULL for a missing given name, read as part of the name",
            )
            if preferred:
                cs.add("name", entity_id=entity, text=fixed, lang=lang, kind=kind, is_preferred=True)
        for name, entity, text in conn.execute(
            r"""select n.id, n.entity_id, n.text from name n
               join changeset c on c.id = n.changeset_id and c.pipeline = 'names.latin'
               where n.kind = 'transliteration' and n.text ~ '(^|\s)NULL(\s|$)'"""
        ).fetchall():
            cs.add(
                "name_drop",
                name_id=name,
                entity_id=entity,
                text=text,
                reason="a transliteration that carried over the source's Latin NULL for a missing name part",
            )
        staged = {str(row["name_id"]) for row in cs.rows.get("name_drop", [])}
        for name, entity, text, reason, writer in conn.execute(
            """select distinct on (n.id) n.id, n.entity_id, n.text, d.reason, c.pipeline
               from name n
               join changeset c on c.id = n.changeset_id and c.pipeline <> 'identity'
               join name_drop d on d.entity_id = n.entity_id and d.text = n.text
               join changeset dc on dc.id = d.changeset_id and dc.pipeline <> c.pipeline
               where not exists (select from name o join changeset oc on oc.id = o.changeset_id
                                 where o.entity_id = n.entity_id and o.text = n.text and o.id <> n.id
                                   and oc.pipeline <> c.pipeline)
                 and exists (select from name o where o.entity_id = n.entity_id and o.text <> n.text)
               order by n.id, d.recorded_from desc"""
        ).fetchall():
            if str(name) not in staged:
                cs.add(
                    "name_drop", name_id=name, entity_id=entity, text=text, reason=f"{reason} ({writer} added it again)"
                )
        return cs.write()
