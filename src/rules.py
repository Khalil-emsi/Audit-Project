"""Sprint 3 — Détection par règles (approche « SIEM »).

Chaque règle produit des alertes (utilisateur, jour). Les seuils sont fixés
A PRIORI, à partir de la distribution des données ou de l'historique de
l'utilisateur, jamais à partir de la vérité terrain (voir methodologie.md §3).

Référence de comportement : les 60 jours calendaires précédents (fenêtre glissante).
Une règle relative à l'historique ne se déclenche que si l'utilisateur a au moins
MIN_ACTIVE_DAYS jours d'activité dans la fenêtre (sinon pas de référence fiable).

Usage : .venv\\Scripts\\python.exe -m src.rules
"""
from __future__ import annotations

import pandas as pd

from src.config import OUT_TABLES, connect

BASELINE_DAYS = 60
MIN_ACTIVE_DAYS = 20      # environ 1 mois ouvré d'historique
SIGMA = 3                 # seuil statistique usuel : 3 écarts-types
EVAL_START = "2010-03-03"  # après 60 jours d'apprentissage (aucune activité malveillante avant juin 2010)

# Métadonnées des règles : utilisées par le rapport et par l'évaluation
RULES = pd.DataFrame([
    ("R01", "Connexion hors heures inhabituelle", "Faible",
     "Connexion hors 7 h – 19 h alors que l'utilisateur ne l'a jamais fait dans les 60 jours précédents.",
     "NIST AC-2(12) · CERT-10", "T1078"),
    ("R02", "Utilisation USB inhabituelle", "Moyenne",
     "Branchement d'un support amovible alors que l'utilisateur n'en a branché aucun dans les 60 jours précédents.",
     "ISO 7.10 · NIST MP-7", "T1052.001"),
    ("R03", "Pic de copies vers USB", "Moyenne",
     "Copies de fichiers vers USB ≥ 10 et > moyenne + 3 σ des jours actifs des 60 jours précédents.",
     "ISO 8.12 · CERT-10, CERT-12", "T1052.001"),
    ("R04", "USB hors heures inhabituel", "Faible",
     "Branchement USB hors 7 h – 19 h alors que l'utilisateur ne l'a jamais fait dans les 60 jours précédents.",
     "ISO 7.10 · CERT-10", "T1052.001"),
    ("R05", "Consultation d'un site de fuite", "Critique",
     "Toute visite d'un domaine de la catégorie « Sites de fuite / divulgation » (liste de surveillance).",
     "ISO 8.23 · CERT-12", "T1567"),
    ("R06", "Consultation d'un site de logiciel espion", "Critique",
     "Toute visite d'un domaine de la catégorie « Logiciels espions / keyloggers ».",
     "ISO 8.23, 8.7", "T1056.001"),
    ("R07", "Hausse de la recherche d'emploi", "Faible",
     "Visites de sites d'emploi ≥ 5 et > moyenne + 3 σ des 60 jours précédents.",
     "CERT-4, CERT-13", "—"),
    ("R08", "Recherche d'emploi puis pic de copies USB", "Critique",
     "R03 déclenchée alors que R07 s'est déclenchée dans les 30 jours précédents (corrélation départ / exfiltration).",
     "CERT-13 · NIST AC-2(13)", "T1052.001"),
    ("R09", "Connexion hors heures sur le poste d'un collègue", "Moyenne",
     "Connexion hors heures sur le poste attitré d'un autre utilisateur (hors rôle ITAdmin).",
     "ISO 5.15 · CERT-11", "T1078"),
    ("R10", "Pic d'envois externes avec pièces jointes", "Faible",
     "Courriels externes avec pièce jointe ≥ 5 et > moyenne + 3 σ des 60 jours précédents.",
     "ISO 5.14, 8.12", "T1048"),
    ("R11", "Pic de consultation de stockage cloud", "Faible",
     "Visites de services de stockage cloud ≥ 5 et > moyenne + 3 σ des 60 jours précédents.",
     "ISO 8.23", "T1567.002"),
], columns=["regle", "nom", "severite", "logique", "referentiel", "attack"])

CRITICAL = RULES.loc[RULES.severite == "Critique", "regle"].tolist()


def baseline_view(con) -> None:
    """Statistiques glissantes sur les 60 jours précédents (jour courant exclu)."""
    w = (f'OVER (PARTITION BY "user" ORDER BY day '
         f"RANGE BETWEEN INTERVAL {BASELINE_DAYS} DAYS PRECEDING AND INTERVAL 1 DAY PRECEDING)")

    def stats(col: str) -> str:
        # moyenne et écart-type sur les jours actifs de la fenêtre
        return (f"sum({col}) {w} AS {col}_s, "
                f"sum({col} * {col}) {w} AS {col}_ss")

    con.execute(f"""
        CREATE OR REPLACE TEMP VIEW ud AS
        SELECT u.*, us.role,
               count(*) {w} AS active_days,
               {stats('logons_ah')}, {stats('usb_connects')}, {stats('usb_ah')},
               {stats('file_copies')}, {stats('web_job')}, {stats('emails_ext_att')}, {stats('web_cloud')}
        FROM user_day u JOIN users us USING ("user")""")


def spike(col: str, floor: int) -> str:
    mean = f"({col}_s / active_days)"
    sd = f"sqrt(greatest({col}_ss / active_days - {mean} * {mean}, 0))"
    return (f"active_days >= {MIN_ACTIVE_DAYS} AND {col} >= {floor} "
            f"AND {col} > {mean} + {SIGMA} * {sd}")


def novelty(col: str) -> str:
    return f"active_days >= {MIN_ACTIVE_DAYS} AND {col} > 0 AND coalesce({col}_s, 0) = 0"


CONDITIONS = {
    "R01": novelty("logons_ah"),
    "R02": novelty("usb_connects"),
    "R03": spike("file_copies", 10),
    "R04": novelty("usb_ah"),
    "R05": "web_leak > 0",
    "R06": "web_spy > 0",
    "R07": spike("web_job", 5),
    "R09": "logons_other_pc_ah > 0 AND role <> 'ITAdmin'",
    "R10": spike("emails_ext_att", 5),
    "R11": spike("web_cloud", 5),
}


def main() -> None:
    con = connect()
    baseline_view(con)
    parts = [f"SELECT '{r}' AS regle, \"user\", day FROM ud WHERE day >= DATE '{EVAL_START}' AND ({c})"
             for r, c in CONDITIONS.items()]
    con.execute(f"CREATE OR REPLACE TABLE alerts_rules AS {' UNION ALL '.join(parts)}")
    # R08 : corrélation R07 (30 jours précédents, jour courant inclus) → R03
    con.execute("""
        INSERT INTO alerts_rules
        SELECT 'R08', a."user", a.day FROM alerts_rules a
        WHERE a.regle = 'R03' AND EXISTS (
            SELECT 1 FROM alerts_rules j
            WHERE j.regle = 'R07' AND j."user" = a."user"
              AND j.day BETWEEN a.day - INTERVAL 30 DAYS AND a.day)""")
    con.execute("CREATE OR REPLACE TABLE rules_meta AS SELECT * FROM RULES")

    summary = con.execute("""
        SELECT regle, count(*) AS alertes, count(DISTINCT "user") AS utilisateurs
        FROM alerts_rules GROUP BY 1 ORDER BY 1""").df()
    summary = RULES[["regle", "nom", "severite"]].merge(summary, on="regle", how="left").fillna(0)
    print(summary.to_string(index=False))
    con.execute("SELECT * FROM alerts_rules ORDER BY day, \"user\", regle").df().to_csv(
        OUT_TABLES / "s3_alertes_regles.csv", index=False)
    RULES.to_csv(OUT_TABLES / "s3_regles_definition.csv", index=False)
    con.close()


if __name__ == "__main__":
    main()
