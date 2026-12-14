"""Construit la table `user_day` (une ligne par utilisateur et par jour d'activité)
dans la base DuckDB. Elle sert aux règles (Sprint 3) et à l'UEBA (Sprint 4).
La vérité terrain n'est PAS utilisée.

Usage : .venv\\Scripts\\python.exe -m src.features
"""
from __future__ import annotations

import time


from src.config import connect
from src.prevention import AFTER_HOURS, WEB_CATEGORIES

# Nom court de colonne pour chaque catégorie web
WEB_COLS = {
    "Stockage cloud / partage de fichiers": "web_cloud",
    "Sites de fuite / divulgation": "web_leak",
    "Logiciels espions / keyloggers": "web_spy",
    "Piratage / torrents": "web_torrent",
    "Forums de piratage / black hat": "web_blackhat",
    "Recherche d'emploi": "web_job",
    "Prise de main à distance": "web_remote",
}


def main() -> None:
    t0 = time.time()
    con = connect()

    # Référentiels utiles (persistés pour les sprints suivants)
    con.execute("""
        CREATE OR REPLACE TABLE users AS
        SELECT user_id AS "user",
               arg_max(role, month) AS role,
               arg_max(functional_unit, month) AS functional_unit,
               arg_max(department, month) AS department,
               arg_max(supervisor, month) AS supervisor,
               max(month) AS dernier_mois_annuaire,
               max(month) < (SELECT max(month) FROM ldap) AS parti
        FROM ldap GROUP BY 1""")
    con.execute("""
        CREATE OR REPLACE TABLE own_pc AS
        SELECT "user", arg_max(pc, n) AS pc FROM (
            SELECT "user", pc, count(*) n FROM logon WHERE activity = 'Logon' GROUP BY 1, 2)
        GROUP BY 1""")
    con.execute("CREATE OR REPLACE TABLE web_category (categorie VARCHAR, col VARCHAR, domaine VARCHAR)")
    con.executemany("INSERT INTO web_category VALUES (?, ?, ?)",
                    [(c, WEB_COLS[c], d) for c, doms in WEB_CATEGORIES.items() for d in doms])

    ah = AFTER_HOURS
    web_sums = ",\n".join(
        f"count(*) FILTER (WHERE c.col = '{col}') AS {col}" for col in WEB_COLS.values())

    con.execute(f"""
        CREATE OR REPLACE TABLE user_day AS
        WITH
        lg AS (
            SELECT l."user", CAST(l.date AS DATE) AS day,
                   count(*) AS logons,
                   count(*) FILTER (WHERE {ah.replace('date', 'l.date')}) AS logons_ah,
                   min(hour(l.date) + minute(l.date) / 60.0) AS first_logon_h,
                   count(DISTINCT l.pc) AS pcs,
                   count(*) FILTER (WHERE o.pc IS NOT NULL AND o."user" <> l."user") AS logons_other_pc,
                   count(*) FILTER (WHERE o.pc IS NOT NULL AND o."user" <> l."user"
                                    AND {ah.replace('date', 'l.date')}) AS logons_other_pc_ah
            FROM logon l LEFT JOIN own_pc o ON o.pc = l.pc
            WHERE l.activity = 'Logon' GROUP BY 1, 2),
        last_act AS (
            SELECT "user", CAST(date AS DATE) AS day, max(hour(date) + minute(date) / 60.0) AS last_act_h
            FROM (SELECT "user", date FROM logon UNION ALL SELECT "user", date FROM device
                  UNION ALL SELECT "user", date FROM file UNION ALL SELECT "user", date FROM email
                  UNION ALL SELECT "user", date FROM http)
            GROUP BY 1, 2),
        dv AS (
            SELECT "user", CAST(date AS DATE) AS day,
                   count(*) AS usb_connects,
                   count(*) FILTER (WHERE {ah}) AS usb_ah
            FROM device WHERE activity = 'Connect' GROUP BY 1, 2),
        fl AS (
            SELECT "user", CAST(date AS DATE) AS day,
                   count(*) AS file_copies,
                   count(*) FILTER (WHERE {ah}) AS file_ah,
                   count(*) FILTER (WHERE lower(filename) LIKE '%.exe') AS file_exe,
                   count(*) FILTER (WHERE lower(filename) LIKE '%.zip') AS file_zip
            FROM file GROUP BY 1, 2),
        em AS (
            SELECT "user", CAST(date AS DATE) AS day,
                   count(*) AS emails,
                   count(*) FILTER (WHERE len(ext) > 0) AS emails_ext,
                   count(*) FILTER (WHERE len(ext) > 0 AND CAST(attachments AS INT) > 0) AS emails_ext_att,
                   count(*) FILTER (WHERE {ah}) AS emails_ah
            FROM (SELECT *, list_filter(string_split(concat_ws(';', "to", cc, bcc), ';'),
                                         lambda x: x <> '' AND x NOT LIKE '%@dtaa.com') AS ext
                  FROM email)
            GROUP BY 1, 2),
        hp AS (
            SELECT h."user", CAST(h.date AS DATE) AS day,
                   count(*) AS http,
                   count(*) FILTER (WHERE {ah.replace('date', 'h.date')}) AS http_ah,
                   {web_sums}
            FROM (SELECT "user", date, regexp_extract(url, '^https?://([^/]+)', 1) AS domaine FROM http) h
            LEFT JOIN web_category c ON c.domaine = h.domaine
            GROUP BY 1, 2),
        keys AS (
            SELECT "user", day FROM lg UNION SELECT "user", day FROM dv UNION SELECT "user", day FROM fl
            UNION SELECT "user", day FROM em UNION SELECT "user", day FROM hp)
        SELECT k."user", k.day,
               coalesce(lg.logons, 0) AS logons, coalesce(lg.logons_ah, 0) AS logons_ah,
               lg.first_logon_h, la.last_act_h,
               coalesce(lg.pcs, 0) AS pcs,
               coalesce(lg.logons_other_pc, 0) AS logons_other_pc,
               coalesce(lg.logons_other_pc_ah, 0) AS logons_other_pc_ah,
               coalesce(dv.usb_connects, 0) AS usb_connects, coalesce(dv.usb_ah, 0) AS usb_ah,
               coalesce(fl.file_copies, 0) AS file_copies, coalesce(fl.file_ah, 0) AS file_ah,
               coalesce(fl.file_exe, 0) AS file_exe, coalesce(fl.file_zip, 0) AS file_zip,
               coalesce(em.emails, 0) AS emails, coalesce(em.emails_ext, 0) AS emails_ext,
               coalesce(em.emails_ext_att, 0) AS emails_ext_att, coalesce(em.emails_ah, 0) AS emails_ah,
               coalesce(hp.http, 0) AS http, coalesce(hp.http_ah, 0) AS http_ah,
               {", ".join(f"coalesce(hp.{c}, 0) AS {c}" for c in WEB_COLS.values())}
        FROM keys k
        LEFT JOIN lg USING ("user", day) LEFT JOIN last_act la USING ("user", day)
        LEFT JOIN dv USING ("user", day) LEFT JOIN fl USING ("user", day)
        LEFT JOIN em USING ("user", day) LEFT JOIN hp USING ("user", day)
        ORDER BY 1, 2""")
    n, u = con.execute('SELECT count(*), count(DISTINCT "user") FROM user_day').fetchone()
    print(f"user_day : {n:,} lignes, {u} utilisateurs ({time.time() - t0:,.0f} s)")
    print(con.execute("DESCRIBE user_day").df()[["column_name", "column_type"]].to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
