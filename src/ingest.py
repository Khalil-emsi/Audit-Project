"""Charge la release CERT r4.2 dans une base DuckDB (data/processed/datacorp.duckdb).

Tables créées :
  logon, device, file, email, http  — journaux d'activité, colonne `date` en TIMESTAMP
  psychometric                      — profils OCEAN
  ldap                              — annuaire mensuel (colonne `month` ajoutée)
  gt_insiders, gt_events            — vérité terrain (clé de réponses), préfixe gt_
                                      pour rappeler qu'elle sert uniquement à l'évaluation

Usage : .venv\\Scripts\\python.exe -m src.ingest [--only logon,device,...]
"""
from __future__ import annotations

import argparse
import csv
import time

import duckdb

from src.config import connect
from src.config import (ANSWERS, CERT_TS_FORMAT, DB_PATH, EVENT_SOURCES,
                        PROCESSED, RAW_RELEASE, RELEASE)


def load_event_source(con: duckdb.DuckDBPyConnection, name: str) -> None:
    path = RAW_RELEASE / f"{name}.csv"
    t0 = time.time()
    con.execute(f"DROP TABLE IF EXISTS {name}")
    # Toutes les colonnes en texte, puis conversion explicite de la date :
    # évite les erreurs de détection de type sur les champs libres (content, to…).
    con.execute(f"""
        CREATE TABLE {name} AS
        SELECT * REPLACE (strptime(date, '{CERT_TS_FORMAT}') AS date)
        FROM read_csv('{path.as_posix()}', header=true, all_varchar=true,
                      quote='"', escape='"', strict_mode=false)
    """)
    n = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    print(f"  {name:<13} {n:>12,} lignes  ({time.time() - t0:,.0f} s)")


def load_psychometric(con: duckdb.DuckDBPyConnection) -> None:
    path = RAW_RELEASE / "psychometric.csv"
    con.execute("DROP TABLE IF EXISTS psychometric")
    con.execute(f"CREATE TABLE psychometric AS SELECT * FROM read_csv('{path.as_posix()}', header=true)")
    n = con.execute("SELECT count(*) FROM psychometric").fetchone()[0]
    print(f"  {'psychometric':<13} {n:>12,} lignes")


def load_ldap(con: duckdb.DuckDBPyConnection) -> None:
    ldap_dir = RAW_RELEASE / "LDAP"
    con.execute("DROP TABLE IF EXISTS ldap")
    con.execute(f"""
        CREATE TABLE ldap AS
        SELECT * EXCLUDE (filename),
               regexp_extract(filename, '(\\d{{4}}-\\d{{2}})\\.csv$', 1) AS month
        FROM read_csv('{(ldap_dir / '*.csv').as_posix()}', header=true,
                      all_varchar=true, filename=true, union_by_name=true)
    """)
    n, m = con.execute("SELECT count(*), count(DISTINCT month) FROM ldap").fetchone()
    print(f"  {'ldap':<13} {n:>12,} lignes  ({m} mois)")


def load_answers(con: duckdb.DuckDBPyConnection) -> None:
    """Vérité terrain. Les fichiers d'événements n'ont pas d'en-tête et leurs
    colonnes varient selon le type ; on garde les 5 champs communs + l'id,
    qui permet la jointure exacte avec les journaux."""
    version = RELEASE.lstrip("r")
    con.execute("DROP TABLE IF EXISTS gt_insiders")
    con.execute(f"""
        CREATE TABLE gt_insiders AS
        SELECT * FROM read_csv('{(ANSWERS / 'insiders.csv').as_posix()}',
                               header=true, all_varchar=true)
        WHERE dataset = '{version}'
    """)

    rows = []
    for scen_dir in sorted(ANSWERS.glob(f"{RELEASE}-*")):
        scenario = scen_dir.name.split("-")[-1]
        for f in sorted(scen_dir.glob("*.csv")):
            with open(f, newline="", encoding="utf-8", errors="replace") as fh:
                for rec in csv.reader(fh):
                    if len(rec) >= 5:
                        rows.append((scenario, rec[0], rec[1], rec[2], rec[3], rec[4]))

    con.execute("DROP TABLE IF EXISTS gt_events")
    con.execute("CREATE TABLE gt_events (scenario VARCHAR, type VARCHAR, id VARCHAR, "
                "date TIMESTAMP, user VARCHAR, pc VARCHAR)")
    con.executemany(
        f"INSERT INTO gt_events VALUES (?, ?, ?, strptime(?, '{CERT_TS_FORMAT}'), ?, ?)", rows)
    ni = con.execute("SELECT count(*) FROM gt_insiders").fetchone()[0]
    print(f"  {'gt_insiders':<13} {ni:>12,} lignes")
    print(f"  {'gt_events':<13} {len(rows):>12,} lignes")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="liste de tables à (re)charger, séparées par des virgules")
    args = parser.parse_args()
    only = set(args.only.split(",")) if args.only else None

    PROCESSED.mkdir(parents=True, exist_ok=True)
    con = connect()
    print(f"Base : {DB_PATH}")
    for name in EVENT_SOURCES:
        if only is None or name in only:
            load_event_source(con, name)
    if only is None or "psychometric" in only:
        load_psychometric(con)
    if only is None or "ldap" in only:
        load_ldap(con)
    if only is None or "answers" in only:
        load_answers(con)
    con.close()


if __name__ == "__main__":
    main()
