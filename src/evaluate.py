"""Évaluation des détections contre la vérité terrain.

Avec src/investigate.py (revue post-incident du Sprint 5), c'est le seul module qui
lit les tables gt_* (clé de réponses). Il est utilisé au Sprint 3 (règles) et au
Sprint 4 (UEBA). Aucun module de détection (features, rules, ueba) ne les lit.

Définitions (voir methodologie.md §3) :
- jour malveillant : couple (utilisateur, jour) avec au moins un événement de la clé de réponses ;
- insider détecté : au moins une alerte sur l'un de ses jours malveillants
  (une alerte un autre jour ne compte pas comme détection de l'acte) ;
- délai de détection : jours entre le premier jour malveillant et la première alerte
  sur un jour malveillant.

Usage (Sprint 3) : .venv\\Scripts\\python.exe -m src.evaluate
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import OUT_FIGURES, OUT_TABLES, connect
from src.rules import CRITICAL, EVAL_START, RULES


def load_truth(con) -> tuple[pd.DataFrame, pd.DataFrame, int, int]:
    insiders = con.execute('SELECT DISTINCT "user", scenario FROM gt_insiders ORDER BY scenario, "user"').df()
    mal_days = con.execute(
        'SELECT DISTINCT "user", CAST(date AS DATE) AS day FROM gt_events ORDER BY 1, 2').df()
    mal_days["day"] = pd.to_datetime(mal_days["day"])
    n_days = con.execute(
        f"SELECT count(DISTINCT day) FROM user_day WHERE day >= DATE '{EVAL_START}'").fetchone()[0]
    n_users = con.execute("SELECT count(*) FROM users").fetchone()[0]
    return insiders, mal_days, n_days, n_users


def evaluate(alerts: pd.DataFrame, label: str, insiders: pd.DataFrame,
             mal_days: pd.DataFrame, n_days: int, n_users: int) -> dict:
    """alerts : DataFrame (user, day) — une ligne par alerte (doublons tolérés)."""
    a = alerts[["user", "day"]].drop_duplicates().copy()
    a["day"] = pd.to_datetime(a["day"])
    ins_set = set(insiders["user"])
    mal = mal_days.assign(malicious=True)
    a = a.merge(mal, on=["user", "day"], how="left")
    a["malicious"] = a["malicious"].fillna(False).astype(bool)

    flagged = set(a["user"])
    detected = set(a.loc[a.malicious, "user"])
    n_alert_days = len(a)
    tp_days = int(a.malicious.sum())
    return {
        "detection": label,
        "jours_alerte": n_alert_days,
        "alertes_par_jour": round(n_alert_days / n_days, 2),
        "utilisateurs_signales": len(flagged),
        "insiders_signales": len(flagged & ins_set),
        "insiders_detectes_sur_jour_malveillant": len(detected),
        "rappel_utilisateurs": round(len(detected) / len(ins_set), 3),
        "precision_utilisateurs": round(len(flagged & ins_set) / len(flagged), 3) if flagged else 0.0,
        "faux_positifs_utilisateurs": len(flagged - ins_set),
        "pct_population_signalee": round(100 * len(flagged) / n_users, 1),
        "rappel_jours": round(tp_days / len(mal_days), 3),
        "precision_jours": round(tp_days / n_alert_days, 3) if n_alert_days else 0.0,
    }


def per_scenario(alerts: pd.DataFrame, label: str, insiders: pd.DataFrame,
                 mal_days: pd.DataFrame) -> list[dict]:
    a = alerts[["user", "day"]].drop_duplicates().copy()
    a["day"] = pd.to_datetime(a["day"])
    hit = a.merge(mal_days, on=["user", "day"])
    det = set(hit["user"])
    rows = []
    for sc, g in insiders.groupby("scenario"):
        rows.append({"detection": label, "scenario": sc, "insiders": len(g),
                     "detectes": len(set(g["user"]) & det),
                     "rappel": round(len(set(g["user"]) & det) / len(g), 3)})
    return rows


def time_to_detect(alerts: pd.DataFrame, label: str, insiders: pd.DataFrame,
                   mal_days: pd.DataFrame) -> pd.DataFrame:
    a = alerts[["user", "day"]].drop_duplicates().copy()
    a["day"] = pd.to_datetime(a["day"])
    first_mal = mal_days.groupby("user").day.agg(["min", "max"]).rename(
        columns={"min": "debut", "max": "fin"})
    hit = a.merge(mal_days, on=["user", "day"]).groupby("user").day.min().rename("premiere_detection")
    df = insiders.set_index("user").join(first_mal).join(hit).reset_index()
    df["delai_jours"] = (df.premiere_detection - df.debut).dt.days
    df["duree_activite_jours"] = (df.fin - df.debut).dt.days
    df["detection"] = label
    return df


def main() -> None:
    con = connect(read_only=True)
    insiders, mal_days, n_days, n_users = load_truth(con)
    alerts = con.execute('SELECT regle, "user", day FROM alerts_rules').df()
    con.close()

    sets = {f"{r} {n}": alerts[alerts.regle == r] for r, n in zip(RULES.regle, RULES.nom)}
    # Regroupements par niveau de sévérité (sévérités fixées avant l'évaluation)
    medium = RULES.loc[RULES.severite == "Moyenne", "regle"].tolist()
    sets["Règles critiques (R05, R06, R08)"] = alerts[alerts.regle.isin(CRITICAL)]
    sets["Règles critiques + moyennes"] = alerts[alerts.regle.isin(CRITICAL + medium)]
    sets["Toutes les règles"] = alerts

    ev = pd.DataFrame([evaluate(a, k, insiders, mal_days, n_days, n_users) for k, a in sets.items()])
    ev.to_csv(OUT_TABLES / "s3_eval_regles.csv", index=False)
    print(ev.to_string(index=False))

    sc = pd.DataFrame([r for k, a in sets.items() for r in per_scenario(a, k, insiders, mal_days)])
    sc_wide = sc.pivot(index="detection", columns="scenario", values="rappel")
    sc_wide.columns = [f"rappel_scenario_{c}" for c in sc_wide.columns]
    sc_wide = sc_wide.loc[list(sets)].reset_index()
    sc_wide.to_csv(OUT_TABLES / "s3_eval_par_scenario.csv", index=False)
    print("\n", sc_wide.to_string(index=False))

    ttd = pd.concat([time_to_detect(sets[k], k, insiders, mal_days)
                     for k in ("Règles critiques (R05, R06, R08)", "Règles critiques + moyennes",
                               "Toutes les règles")])
    ttd.to_csv(OUT_TABLES / "s3_delai_detection.csv", index=False)
    s = ttd.groupby(["detection", "scenario"]).agg(
        insiders=("user", "count"), detectes=("premiere_detection", "count"),
        delai_median_jours=("delai_jours", "median"), delai_max_jours=("delai_jours", "max"),
        duree_activite_mediane=("duree_activite_jours", "median")).reset_index()
    s.to_csv(OUT_TABLES / "s3_delai_detection_synthese.csv", index=False)
    print("\n", s.to_string(index=False))

    # Figure : rappel vs volume d'alertes par règle
    per_rule = ev.iloc[: len(RULES)]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.scatter(per_rule.alertes_par_jour, per_rule.rappel_utilisateurs,
               s=40 + 400 * per_rule.precision_utilisateurs, alpha=0.6, color="tab:blue")
    taken: list[tuple[float, float]] = []
    for _, r in per_rule.iterrows():
        pos = (r.alertes_par_jour, r.rappel_utilisateurs)
        # décale l'étiquette vers le bas si un point voisin a déjà la sienne
        close = any(abs(pos[1] - y) < 0.02 and 0.6 < (pos[0] + 1e-3) / (x + 1e-3) < 1.6 for x, y in taken)
        ax.annotate(r.detection.split()[0], pos, xytext=(5, -12 if close else 3),
                    textcoords="offset points", fontsize=9)
        taken.append(pos)
    ax.set_xscale("symlog", linthresh=0.1)
    ax.set_xlabel("Alertes par jour (échelle log)")
    ax.set_ylabel("Rappel (part des 70 insiders détectés)")
    ax.set_title("Règles : rappel vs charge d'alertes (taille du point = précision)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s3_regles_rappel_charge.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
