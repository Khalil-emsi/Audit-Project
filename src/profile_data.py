"""Profil des données (Sprint 1) : inventaire, qualité, couverture, volumétrie.

Produit dans outputs/tables/ :
  s1_inventaire_sources.csv   — lignes, utilisateurs, postes, période par source
  s1_valeurs_manquantes.csv   — valeurs vides ou nulles par colonne
  s1_doublons.csv             — identifiants d'événements en double
  s1_ldap_effectifs.csv       — effectif, arrivées, départs par mois
  s1_couverture_utilisateurs.csv — utilisateurs vus dans les journaux et dans l'annuaire
  s1_volumes_horaires.csv     — part de l'activité hors heures ouvrées, par source
  s1_email_exposition.csv, s1_usb_par_role.csv, s1_postes_et_sessions.csv
  s1_verite_terrain_resume.csv — taille de la vérité terrain (comptes agrégés uniquement)
et dans outputs/figures/ :
  s1_volume_quotidien.png, s1_profil_horaire.png, s1_effectifs_ldap.png

Usage : .venv\\Scripts\\python.exe -m src.profile_data
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import EVENT_SOURCES, OUT_FIGURES, OUT_TABLES, connect

# Heures ouvrées supposées (hypothèse d'audit, à confirmer par la distribution observée)
WORK_START, WORK_END = 7, 19


def q(con, sql: str) -> pd.DataFrame:
    return con.execute(sql).df()


def inventory(con) -> pd.DataFrame:
    parts = []
    for t in EVENT_SOURCES:
        parts.append(f"""
            SELECT '{t}' AS source, count(*) AS lignes,
                   count(DISTINCT "user") AS utilisateurs,
                   count(DISTINCT pc) AS postes,
                   min(date) AS debut, max(date) AS fin,
                   count(DISTINCT CAST(date AS DATE)) AS jours_actifs
            FROM {t}""")
    return q(con, " UNION ALL ".join(parts))


def missing_values(con) -> pd.DataFrame:
    rows = []
    for t in EVENT_SOURCES + ["psychometric", "ldap"]:
        cols = q(con, f"DESCRIBE {t}")["column_name"].tolist()
        total = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        exprs = ", ".join(
            f"count(*) FILTER (WHERE \"{c}\" IS NULL OR trim(CAST(\"{c}\" AS VARCHAR)) = '') AS \"{c}\""
            for c in cols)
        counts = con.execute(f"SELECT {exprs} FROM {t}").fetchone()
        for c, n in zip(cols, counts):
            rows.append({"table": t, "colonne": c, "vides": n,
                         "pct": round(100 * n / total, 3) if total else 0})
    return pd.DataFrame(rows)


def duplicates(con) -> pd.DataFrame:
    parts = [f"SELECT '{t}' AS source, count(*) - count(DISTINCT id) AS ids_en_double FROM {t}"
             for t in EVENT_SOURCES]
    return q(con, " UNION ALL ".join(parts))


def ldap_headcount(con) -> pd.DataFrame:
    return q(con, """
        WITH m AS (SELECT DISTINCT month, user_id FROM ldap),
        lagged AS (
            SELECT month,
                   count(*) AS effectif,
                   lag(count(*)) OVER (ORDER BY month) AS effectif_precedent
            FROM m GROUP BY month),
        moves AS (
            SELECT cur.month,
                   count(*) FILTER (WHERE prev.user_id IS NULL) AS arrivees
            FROM m cur
            LEFT JOIN m prev
              ON prev.user_id = cur.user_id
             AND prev.month = strftime(CAST(cur.month || '-01' AS DATE) - INTERVAL 1 MONTH, '%Y-%m')
            GROUP BY cur.month),
        leavers AS (
            SELECT strftime(CAST(prev.month || '-01' AS DATE) + INTERVAL 1 MONTH, '%Y-%m') AS month,
                   count(*) AS departs
            FROM m prev
            LEFT JOIN m nxt
              ON nxt.user_id = prev.user_id
             AND nxt.month = strftime(CAST(prev.month || '-01' AS DATE) + INTERVAL 1 MONTH, '%Y-%m')
            WHERE nxt.user_id IS NULL
            GROUP BY 1)
        SELECT l.month, l.effectif,
               CASE WHEN l.effectif_precedent IS NULL THEN NULL ELSE mv.arrivees END AS arrivees,
               coalesce(lv.departs, 0) AS departs
        FROM lagged l
        JOIN moves mv USING (month)
        LEFT JOIN leavers lv USING (month)
        ORDER BY month""")


def user_coverage(con) -> pd.DataFrame:
    union = " UNION ".join(f'SELECT DISTINCT "user" AS u FROM {t}' for t in EVENT_SOURCES)
    return q(con, f"""
        WITH logs AS ({union}),
             dir AS (SELECT DISTINCT user_id AS u FROM ldap),
             psy AS (SELECT DISTINCT user_id AS u FROM psychometric)
        SELECT
          (SELECT count(*) FROM logs) AS utilisateurs_dans_journaux,
          (SELECT count(*) FROM dir) AS utilisateurs_dans_annuaire,
          (SELECT count(*) FROM psy) AS utilisateurs_psychometrie,
          (SELECT count(*) FROM logs WHERE u NOT IN (SELECT u FROM dir)) AS journaux_hors_annuaire,
          (SELECT count(*) FROM dir WHERE u NOT IN (SELECT u FROM logs)) AS annuaire_sans_activite""")


def after_hours(con) -> pd.DataFrame:
    parts = [f"""
        SELECT '{t}' AS source, count(*) AS total,
               count(*) FILTER (WHERE hour(date) < {WORK_START} OR hour(date) >= {WORK_END}) AS hors_heures,
               count(*) FILTER (WHERE dayofweek(date) IN (0, 6)) AS week_end
        FROM {t}""" for t in EVENT_SOURCES]
    df = q(con, " UNION ALL ".join(parts))
    df["pct_hors_heures"] = (100 * df.hors_heures / df.total).round(2)
    df["pct_week_end"] = (100 * df.week_end / df.total).round(2)
    return df


def email_exposure(con) -> pd.DataFrame:
    return q(con, """
        WITH e AS (
          SELECT *, list_filter(string_split(concat_ws(';', "to", cc, bcc), ';'),
                                lambda x: x <> '' AND x NOT LIKE '%@dtaa.com') AS ext
          FROM email)
        SELECT count(*) AS total,
               count(*) FILTER (WHERE "from" NOT LIKE '%@dtaa.com') AS depuis_adresse_perso,
               count(DISTINCT "user") FILTER (WHERE "from" NOT LIKE '%@dtaa.com') AS users_adresse_perso,
               count(*) FILTER (WHERE len(ext) > 0) AS avec_dest_externe,
               count(*) FILTER (WHERE CAST(attachments AS INT) > 0) AS avec_pj,
               count(*) FILTER (WHERE len(ext) > 0 AND CAST(attachments AS INT) > 0) AS externe_avec_pj
        FROM e""")


def usb_by_role(con) -> pd.DataFrame:
    return q(con, """
        SELECT l.role, count(DISTINCT d."user") AS utilisateurs_usb,
               count(DISTINCT l.user_id) AS effectif,
               round(100.0 * count(DISTINCT d."user") / count(DISTINCT l.user_id), 1) AS pct
        FROM (SELECT DISTINCT user_id, role FROM ldap) l
        LEFT JOIN (SELECT DISTINCT "user" FROM device) d ON d."user" = l.user_id
        GROUP BY 1 ORDER BY effectif DESC, l.role""")


def workstation_usage(con) -> pd.DataFrame:
    return q(con, """
        WITH u AS (SELECT "user", pc, count(*) n FROM logon WHERE activity = 'Logon' GROUP BY 1, 2)
        SELECT (SELECT count(DISTINCT pc) FROM logon) AS postes,
               (SELECT count(*) FROM (SELECT "user" FROM u GROUP BY 1 HAVING count(*) > 1))
                   AS utilisateurs_plusieurs_postes,
               (SELECT count(*) FROM logon WHERE activity = 'Logon') AS logons,
               (SELECT count(*) FROM logon WHERE activity = 'Logoff') AS logoffs,
               (SELECT count(*) FROM device WHERE activity = 'Connect') AS usb_connect,
               (SELECT count(*) FROM device WHERE activity = 'Disconnect') AS usb_disconnect,
               (SELECT count(DISTINCT regexp_extract(url, '^https?://([^/]+)', 1)) FROM http)
                   AS domaines_web""")


def ground_truth_summary(con) -> pd.DataFrame:
    # Comptes agrégés seulement : nécessaires pour dimensionner l'évaluation.
    # Les id ne sont uniques qu'à l'intérieur d'un fichier : jointure par (type, id).
    union = " UNION ALL ".join(f"SELECT '{t}' AS type, id FROM {t}" for t in EVENT_SOURCES)
    return q(con, f"""
        WITH logs AS ({union}),
        ev AS (
            SELECT e.scenario, e.type, e.id,
                   EXISTS (SELECT 1 FROM logs l WHERE l.type = e.type AND l.id = e.id) AS trouve
            FROM gt_events e)
        SELECT i.scenario,
               count(DISTINCT i."user") AS insiders,
               (SELECT count(*) FROM ev WHERE ev.scenario = i.scenario) AS evenements,
               (SELECT count(*) FROM ev WHERE ev.scenario = i.scenario AND trouve)
                   AS evenements_retrouves_dans_journaux
        FROM gt_insiders i GROUP BY i.scenario ORDER BY i.scenario""")


def figures(con) -> None:
    OUT_FIGURES.mkdir(parents=True, exist_ok=True)

    daily = q(con, " UNION ALL ".join(
        f"SELECT '{t}' AS source, CAST(date AS DATE) AS jour, count(*) AS n FROM {t} GROUP BY 2"
        for t in EVENT_SOURCES))
    fig, axes = plt.subplots(len(EVENT_SOURCES), 1, figsize=(11, 10), sharex=True)
    for ax, t in zip(axes, EVENT_SOURCES):
        d = daily[daily.source == t].sort_values("jour")
        ax.plot(d.jour, d.n, lw=0.8)
        ax.set_ylabel(t)
        ax.grid(alpha=0.3)
    axes[0].set_title("Volume quotidien d'événements par source")
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s1_volume_quotidien.png", dpi=150)
    plt.close(fig)

    hourly = q(con, " UNION ALL ".join(
        f"SELECT '{t}' AS source, hour(date) AS heure, count(*) AS n FROM {t} GROUP BY 2"
        for t in EVENT_SOURCES))
    hourly["part"] = hourly.n / hourly.groupby("source").n.transform("sum")
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for t in EVENT_SOURCES:
        d = hourly[hourly.source == t].sort_values("heure")
        ax.plot(d.heure, 100 * d.part, marker="o", ms=3, label=t)
    ax.axvspan(-0.5, WORK_START - 0.5, color="grey", alpha=0.12)
    ax.axvspan(WORK_END - 0.5, 23.5, color="grey", alpha=0.12, label="hors heures ouvrées (hypothèse)")
    ax.set_xticks(range(24))
    ax.set_xlabel("Heure")
    ax.set_ylabel("% des événements de la source")
    ax.set_title("Profil horaire de l'activité")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s1_profil_horaire.png", dpi=150)
    plt.close(fig)


def headcount_figure(hc: pd.DataFrame) -> None:
    fig, ax1 = plt.subplots(figsize=(10, 4))
    ax1.plot(hc.month, hc.effectif, marker="o", color="tab:blue", label="effectif")
    ax1.set_ylabel("Effectif (annuaire)")
    ax2 = ax1.twinx()
    ax2.bar(hc.month, hc.departs, alpha=0.35, color="tab:red", label="départs")
    ax2.set_ylabel("Départs dans le mois")
    ax1.set_title("Effectif et départs mensuels (annuaire LDAP)")
    ax1.tick_params(axis="x", rotation=60)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s1_effectifs_ldap.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)

    outputs = {
        "s1_inventaire_sources": inventory(con),
        "s1_valeurs_manquantes": missing_values(con),
        "s1_doublons": duplicates(con),
        "s1_ldap_effectifs": ldap_headcount(con),
        "s1_couverture_utilisateurs": user_coverage(con),
        "s1_volumes_horaires": after_hours(con),
        "s1_email_exposition": email_exposure(con),
        "s1_usb_par_role": usb_by_role(con),
        "s1_postes_et_sessions": workstation_usage(con),
        "s1_verite_terrain_resume": ground_truth_summary(con),
    }
    for name, df in outputs.items():
        df.to_csv(OUT_TABLES / f"{name}.csv", index=False)
        print(f"\n=== {name} ===")
        print(df.to_string(index=False) if name != "s1_valeurs_manquantes"
              else df[df.vides > 0].to_string(index=False) or "(aucune)")

    figures(con)
    headcount_figure(outputs["s1_ldap_effectifs"])
    con.close()
    print("\nFigures écrites dans", OUT_FIGURES)


if __name__ == "__main__":
    main()
