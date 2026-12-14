"""Sprint 2 — Tests des contrôles de prévention à partir des journaux.

Chaque fonction `t_*` correspond à un test d'audit et écrit un ou plusieurs
fichiers outputs/tables/s2_*.csv. La vérité terrain (tables gt_*) n'est PAS utilisée.

Usage : .venv\\Scripts\\python.exe -m src.prevention
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import OUT_FIGURES, OUT_TABLES, connect

WORK_START, WORK_END = 7, 19  # hypothèse validée au Sprint 1 (profil horaire)
AFTER_HOURS = f"(hour(date) < {WORK_START} OR hour(date) >= {WORK_END})"
WEEKEND = "(dayofweek(date) IN (0, 6))"

# Catégories de filtrage web : classement standard des domaines (type filtre URL
# commercial), établi à partir du nom de domaine uniquement.
WEB_CATEGORIES = {
    "Stockage cloud / partage de fichiers": [
        "4shared.com", "dropbox.com", "fileserve.com", "filesonic.com", "filestube.com",
        "mediafire.com", "megaupload.com", "yousendit.com"],
    "Sites de fuite / divulgation": ["wikileaks.org"],
    "Logiciels espions / keyloggers": [
        "www.actualkeylogger.com", "www.best-spy-soft.com", "www.dailykeylogger.com",
        "www.keylogpc.com", "www.refog.com", "www.relytec.com", "www.softactivity.com",
        "www.spectorsoft.com", "www.webwatchernow.com", "www.wellresearchedreviews.com",
        "www.actionalert.com"],
    "Piratage / torrents": [
        "btjunkie.org", "demonoid.me", "kat.ph", "thepiratebay.org", "torrentz.eu"],
    "Forums de piratage / black hat": ["blackhatworld.com"],
    "Recherche d'emploi": [
        "careerbuilder.com", "indeed.com", "monster.com", "simplyhired.com",
        "job-hunt.org", "jobhuntersbible.com", "taleo.net"],
    "Prise de main à distance": ["logmein.com", "gotomeeting.com", "citrixonline.com"],
}


def save(df: pd.DataFrame, name: str) -> pd.DataFrame:
    df.to_csv(OUT_TABLES / f"{name}.csv", index=False)
    print(f"\n=== {name} ===")
    print(df.to_string(index=False))
    return df


def build_helpers(con) -> None:
    """Tables temporaires réutilisées par plusieurs tests."""
    # Mois de présence dans l'annuaire ; départ = mois suivant le dernier mois présent
    con.execute("""
        CREATE TEMP TABLE users AS
        SELECT user_id AS "user",
               arg_max(role, month) AS role,
               max(month) AS dernier_mois_annuaire,
               CASE WHEN max(month) < (SELECT max(month) FROM ldap)
                    THEN CAST(max(month) || '-01' AS DATE) + INTERVAL 1 MONTH END AS retrait_annuaire
        FROM ldap GROUP BY 1""")
    # Poste attitré = poste le plus utilisé à la connexion
    con.execute("""
        CREATE TEMP TABLE own_pc AS
        SELECT "user", pc FROM (
            SELECT "user", pc, count(*) n FROM logon WHERE activity = 'Logon' GROUP BY 1, 2)
        QUALIFY row_number() OVER (PARTITION BY "user" ORDER BY n DESC, pc) = 1""")
    con.execute("""
        CREATE TEMP VIEW all_events AS
        SELECT 'logon' AS src, "user", pc, date FROM logon
        UNION ALL SELECT 'device', "user", pc, date FROM device
        UNION ALL SELECT 'file', "user", pc, date FROM file
        UNION ALL SELECT 'email', "user", pc, date FROM email
        UNION ALL SELECT 'http', "user", pc, date FROM http""")


# --- P1 : comptes des collaborateurs partis (ISO 6.5, NIST PS-4 / AC-2, CERT-13)
def t_departures(con) -> None:
    per_user = con.execute("""
        WITH last AS (SELECT "user", max(date) AS derniere_activite FROM all_events GROUP BY 1)
        SELECT u."user", u.role, u.dernier_mois_annuaire, u.retrait_annuaire, l.derniere_activite,
               date_diff('day', CAST(u.retrait_annuaire AS DATE), CAST(l.derniere_activite AS DATE))
                   AS jours_activite_apres_retrait,
               (SELECT count(*) FROM all_events e
                 WHERE e."user" = u."user" AND e.date >= u.retrait_annuaire) AS evenements_apres_retrait
        FROM users u JOIN last l USING ("user")
        WHERE u.retrait_annuaire IS NOT NULL
        ORDER BY u.retrait_annuaire, 1""").df()
    per_user.to_csv(OUT_TABLES / "s2_departs_detail.csv", index=False)

    # Un instantané mensuel exclut déjà les personnes qui partent dans le mois :
    # l'activité se poursuit donc après le retrait de l'annuaire, jusqu'au dernier jour.
    lat = per_user.jours_activite_apres_retrait
    summary = pd.DataFrame([{
        "departs": len(per_user),
        "comptes_utilises_apres_retrait_annuaire": int((per_user.evenements_apres_retrait > 0).sum()),
        "evenements_apres_retrait": int(per_user.evenements_apres_retrait.sum()),
        "jours_activite_apres_retrait_median": float(lat.median()),
        "jours_activite_apres_retrait_max": int(lat.max()),
        "departs_plus_de_15j_apres_retrait": int((lat > 15).sum()),
        "itadmins_partis": int((per_user.role == "ITAdmin").sum()),
    }])
    save(summary, "s2_departs_synthese")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(lat, bins=range(int(lat.min()), int(lat.max()) + 2), color="tab:red", alpha=0.7)
    ax.set_xlabel("Jours d'activité après le retrait de l'annuaire")
    ax.set_ylabel("Collaborateurs partis")
    ax.set_title("Comptes encore utilisés après le retrait de l'annuaire")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s2_latence_retrait_annuaire.png", dpi=150)
    plt.close(fig)


# --- P2 : accès aux postes (ISO 5.15 / 5.18, NIST AC-6, CERT-11)
def t_workstations(con) -> None:
    df = con.execute(f"""
        WITH lg AS (
            SELECT l."user", l.pc, l.date,
                   o.pc AS poste_attitre,
                   other."user" AS proprietaire
            FROM logon l
            JOIN own_pc o ON o."user" = l."user"
            LEFT JOIN own_pc other ON other.pc = l.pc AND other."user" <> l."user"
            WHERE l.activity = 'Logon')
        SELECT
          CASE WHEN u.role = 'ITAdmin' THEN 'ITAdmin' ELSE 'Autres' END AS population,
          count(*) AS logons,
          count(*) FILTER (WHERE pc <> poste_attitre) AS logons_hors_poste_attitre,
          count(*) FILTER (WHERE proprietaire IS NOT NULL) AS logons_sur_poste_d_un_autre,
          count(DISTINCT lg."user") FILTER (WHERE proprietaire IS NOT NULL) AS users_sur_poste_d_un_autre,
          count(*) FILTER (WHERE proprietaire IS NOT NULL AND {AFTER_HOURS}) AS dont_hors_heures
        FROM lg JOIN users u ON u."user" = lg."user"
        GROUP BY 1 ORDER BY 1 DESC""").df()
    save(df, "s2_postes_acces")


# --- P3 : comptes à privilèges (ISO 8.2, NIST AC-6, CERT-8)
def t_privileged(con) -> None:
    df = con.execute(f"""
        WITH per_user AS (
            SELECT u."user", u.role = 'ITAdmin' AS itadmin,
                   count(DISTINCT l.pc) AS postes,
                   count(*) FILTER (WHERE {AFTER_HOURS.replace('date', 'l.date')}) * 1.0
                       / count(*) AS part_logons_hors_heures
            FROM users u JOIN logon l ON l."user" = u."user" AND l.activity = 'Logon'
            GROUP BY 1, 2),
        usb AS (SELECT DISTINCT "user" FROM device)
        SELECT CASE WHEN itadmin THEN 'ITAdmin' ELSE 'Autres' END AS population,
               count(*) AS utilisateurs,
               median(postes) AS postes_median,
               max(postes) AS postes_max,
               round(100 * avg(part_logons_hors_heures), 2) AS pct_logons_hors_heures_moyen,
               count(*) FILTER (WHERE part_logons_hors_heures > 0) AS users_avec_logon_hors_heures,
               count(*) FILTER (WHERE p."user" IN (SELECT "user" FROM usb)) AS users_usb
        FROM per_user p GROUP BY 1 ORDER BY 1 DESC""").df()
    save(df, "s2_privileges")


# --- P4 : encadrement des horaires (NIST AC-2(12), CERT-10)
def t_after_hours(con) -> None:
    df = con.execute(f"""
        WITH lg AS (SELECT * FROM logon WHERE activity = 'Logon')
        SELECT count(*) AS logons,
               count(*) FILTER (WHERE {AFTER_HOURS}) AS logons_hors_heures,
               count(*) FILTER (WHERE {WEEKEND}) AS logons_week_end,
               count(DISTINCT "user") FILTER (WHERE {AFTER_HOURS}) AS users_hors_heures,
               count(DISTINCT "user") FILTER (WHERE {WEEKEND}) AS users_week_end,
               count(DISTINCT "user") FILTER (WHERE hour(date) BETWEEN 0 AND 4) AS users_entre_0h_et_5h
        FROM lg""").df()
    save(df, "s2_horaires")
    usb = con.execute(f"""
        SELECT count(*) AS usb_connect,
               count(*) FILTER (WHERE {AFTER_HOURS}) AS usb_hors_heures,
               count(DISTINCT "user") FILTER (WHERE {AFTER_HOURS}) AS users_usb_hors_heures,
               (SELECT count(*) FROM file WHERE {AFTER_HOURS}) AS copies_hors_heures,
               (SELECT count(DISTINCT "user") FROM file WHERE {AFTER_HOURS}) AS users_copies_hors_heures
        FROM device WHERE activity = 'Connect'""").df()
    save(usb, "s2_usb_hors_heures")


# --- P5 : supports amovibles (ISO 7.10 / 8.12, NIST MP-7, CERT-12)
def t_removable_media(con) -> None:
    df = con.execute("""
        WITH d AS (SELECT "user", CAST(date AS DATE) AS jour, count(*) AS n
                   FROM device WHERE activity = 'Connect' GROUP BY 1, 2),
             f AS (SELECT "user", CAST(date AS DATE) AS jour, count(*) AS n FROM file GROUP BY 1, 2)
        SELECT (SELECT count(DISTINCT "user") FROM device) AS users_usb,
               (SELECT count(*) FROM users) AS effectif_total,
               (SELECT count(*) FROM device WHERE activity = 'Connect') AS branchements,
               (SELECT count(*) FROM file) AS fichiers_copies,
               (SELECT max(n) FROM d) AS max_branchements_jour_user,
               (SELECT max(n) FROM f) AS max_copies_jour_user,
               (SELECT quantile_cont(n, 0.99) FROM f) AS copies_jour_user_p99""").df()
    save(df, "s2_usb_synthese")
    ext = con.execute(r"""
        SELECT lower(regexp_extract(filename, '\.([A-Za-z0-9]+)$', 1)) AS extension,
               count(*) AS copies, count(DISTINCT "user") AS utilisateurs
        FROM file GROUP BY 1 ORDER BY 2 DESC, 1""").df()
    save(ext, "s2_usb_extensions")


# --- P6 : messagerie (ISO 5.14 / 8.12, CERT-12)
def t_email(con) -> None:
    df = con.execute("""
        WITH e AS (
          SELECT *, list_filter(string_split(concat_ws(';', "to", cc, bcc), ';'),
                                lambda x: x <> '' AND x NOT LIKE '%@dtaa.com') AS ext
          FROM email),
        per_user AS (
          SELECT "user",
                 count(*) FILTER (WHERE len(ext) > 0 AND CAST(attachments AS INT) > 0) AS ext_pj,
                 count(*) FILTER (WHERE "from" NOT LIKE '%@dtaa.com') AS perso
          FROM e GROUP BY 1)
        SELECT count(*) AS utilisateurs,
               count(*) FILTER (WHERE ext_pj > 0) AS users_envoi_externe_avec_pj,
               count(*) FILTER (WHERE perso > 0) AS users_adresse_perso,
               median(ext_pj) AS envois_ext_pj_median_par_user,
               max(ext_pj) AS envois_ext_pj_max_par_user
        FROM per_user""").df()
    save(df, "s2_email_synthese")


# --- P7 : filtrage web (ISO 8.23, MITRE T1567)
def t_web(con) -> None:
    rows = [(cat, d) for cat, doms in WEB_CATEGORIES.items() for d in doms]
    con.execute("CREATE OR REPLACE TEMP TABLE web_cat (categorie VARCHAR, domaine VARCHAR)")
    con.executemany("INSERT INTO web_cat VALUES (?, ?)", rows)
    df = con.execute(f"""
        WITH h AS (SELECT "user", date, regexp_extract(url, '^https?://([^/]+)', 1) AS domaine FROM http)
        SELECT c.categorie,
               count(DISTINCT c.domaine) AS domaines_listes,
               count(DISTINCT h.domaine) AS domaines_visites,
               count(h.domaine) AS visites,
               count(DISTINCT h."user") AS utilisateurs,
               count(h.domaine) FILTER (WHERE {AFTER_HOURS.replace('date', 'h.date')}) AS visites_hors_heures,
               min(h.date) AS premiere_visite, max(h.date) AS derniere_visite
        FROM web_cat c LEFT JOIN h ON h.domaine = c.domaine
        GROUP BY 1 ORDER BY utilisateurs DESC, c.categorie""").df()
    save(df, "s2_web_categories")
    pd.DataFrame(rows, columns=["categorie", "domaine"]).to_csv(
        OUT_TABLES / "s2_web_referentiel_categories.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 4))
    d = df.sort_values("utilisateurs", kind="mergesort")
    ax.barh(d.categorie, d.utilisateurs, color="tab:orange")
    for y, v in enumerate(d.utilisateurs):
        ax.text(v + 5, y, str(v), va="center", fontsize=8)
    ax.set_xlabel("Utilisateurs ayant accédé au moins une fois")
    ax.set_title("Accès aux catégories web à risque (aucun blocage journalisé)")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s2_web_categories.png", dpi=150)
    plt.close(fig)


def main() -> None:
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    OUT_FIGURES.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    build_helpers(con)
    for test in (t_departures, t_workstations, t_privileged, t_after_hours,
                 t_removable_media, t_email, t_web):
        test(con)
    con.close()


if __name__ == "__main__":
    main()
