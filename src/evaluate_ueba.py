"""Sprint 4 — Évaluation de l'UEBA et comparaison avec les règles, à charge d'analyste égale.

Protocole (fixé avant l'évaluation) :
- budget d'alertes : chaque jour, l'analyste traite les K jours-utilisateurs les mieux
  classés (K = 1, 2, 5), puis la même chose combinée aux règles critiques (hybride) ;
- classement des utilisateurs : score maximal de chaque utilisateur sur la période
  → AUC et précision des K premiers (P@K) ;
- analyse psychométrique : uniquement pour évaluer si ces données, dont la collecte
  est discutable (constat P13), apporteraient quoi que ce soit.

Usage : .venv\\Scripts\\python.exe -m src.evaluate_ueba
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.config import OUT_FIGURES, OUT_TABLES, connect
from src.evaluate import evaluate, load_truth, per_scenario, time_to_detect
from src.rules import CRITICAL, RULES

BUDGETS = [1, 2, 5]
SCORES = {"s_stat": "UEBA statistique", "s_if": "UEBA Isolation Forest",
          "s_exf": "UEBA exfiltration (itération 2)"}


def top_k_per_day(scores: pd.DataFrame, col: str, k: int) -> pd.DataFrame:
    # Tri stable avec départage par identifiant : résultat identique d'une exécution à l'autre
    return (scores.sort_values([col, "user"], ascending=[False, True], kind="mergesort")
            .groupby("day", sort=False).head(k)[["user", "day"]])


def main() -> None:
    con = connect(read_only=True)
    insiders, mal_days, n_days, n_users = load_truth(con)
    scores = con.execute('SELECT "user", day, role, s_stat, s_if, s_exf, explication FROM ueba_scores').df()
    rules = con.execute('SELECT regle, "user", day FROM alerts_rules').df()
    psy = con.execute("SELECT user_id AS \"user\", O, C, E, A, N FROM psychometric").df()
    con.close()
    scores["day"] = pd.to_datetime(scores["day"])
    rules["day"] = pd.to_datetime(rules["day"])
    crit = rules[rules.regle.isin(CRITICAL)][["user", "day"]]
    medium = RULES.loc[RULES.severite == "Moyenne", "regle"].tolist()
    crit_med = rules[rules.regle.isin(CRITICAL + medium)][["user", "day"]]

    # --- 1. Évaluation à budget d'alertes fixe
    sets: dict[str, pd.DataFrame] = {
        "Règles critiques (réf. Sprint 3)": crit,
        "Règles critiques + moyennes (réf. Sprint 3)": crit_med,
    }
    for col, name in SCORES.items():
        for k in BUDGETS:
            topk = top_k_per_day(scores, col, k)
            sets[f"{name} — {k}/jour"] = topk
            sets[f"Hybride : critiques + {name} — {k}/jour"] = pd.concat([crit, topk])
    ev = pd.DataFrame([evaluate(a, k, insiders, mal_days, n_days, n_users) for k, a in sets.items()])
    ev.to_csv(OUT_TABLES / "s4_eval_ueba.csv", index=False)
    cols = ["detection", "alertes_par_jour", "utilisateurs_signales", "insiders_detectes_sur_jour_malveillant",
            "rappel_utilisateurs", "precision_utilisateurs", "rappel_jours", "precision_jours"]
    print(ev[cols].to_string(index=False))

    sc = pd.DataFrame([r for k, a in sets.items() for r in per_scenario(a, k, insiders, mal_days)])
    sc_wide = sc.pivot(index="detection", columns="scenario", values="rappel")
    sc_wide.columns = [f"rappel_scenario_{c}" for c in sc_wide.columns]
    sc_wide = sc_wide.loc[list(sets)].reset_index()
    sc_wide.to_csv(OUT_TABLES / "s4_eval_par_scenario.csv", index=False)
    print("\n" + sc_wide.to_string(index=False))

    ttd = pd.concat([time_to_detect(sets[k], k, insiders, mal_days) for k in sets])
    ttd.to_csv(OUT_TABLES / "s4_delai_detection.csv", index=False)
    s = ttd.groupby(["detection", "scenario"], sort=False).agg(
        detectes=("premiere_detection", "count"),
        delai_median_jours=("delai_jours", "median"),
        duree_activite_mediane=("duree_activite_jours", "median")).reset_index()
    s.to_csv(OUT_TABLES / "s4_delai_detection_synthese.csv", index=False)
    print("\n" + s[s.scenario == "2"].to_string(index=False))

    # --- 2. Classement des utilisateurs (score maximal sur la période)
    ins = insiders.set_index("user").scenario
    rank_rows = []
    per_user = scores.groupby("user")[list(SCORES)].max()
    per_user["insider"] = per_user.index.isin(ins.index)
    for col, name in SCORES.items():
        ranked = per_user.sort_values(col, ascending=False, kind="mergesort")
        row = {"score": name, "auc": round(roc_auc_score(per_user.insider, per_user[col]), 3)}
        for k in (10, 30, 50, 70, 100):
            row[f"P@{k}"] = round(ranked.head(k).insider.mean(), 3)
        top70 = ranked.head(70)
        for scn in sorted(ins.unique()):
            members = ins[ins == scn].index
            row[f"scenario_{scn}_dans_top70"] = int(top70.index.isin(members).sum())
        rank_rows.append(row)
    rk = pd.DataFrame(rank_rows)
    rk.to_csv(OUT_TABLES / "s4_classement_utilisateurs.csv", index=False)
    print("\n" + rk.to_string(index=False))

    # Détail par collaborateur (tableau de bord) : rangs, jour le plus atypique et son explication,
    # jours d'alerte par sévérité. La colonne scénario sert uniquement à l'évaluation.
    detail = per_user.drop(columns="insider").copy()
    for col, short in (("s_if", "if"), ("s_stat", "stat")):
        detail[f"rang_{short}"] = detail[col].rank(ascending=False, method="first").astype(int)
    top_day = (scores.sort_values(["s_stat", "day"], ascending=[False, True], kind="mergesort")
               .drop_duplicates("user").set_index("user"))
    detail["jour_max_stat"] = top_day.day.dt.date
    detail["explication_jour_max"] = top_day.explication
    detail["role"] = scores.drop_duplicates("user").set_index("user").role
    sev = RULES.set_index("regle").severite
    r_days = rules.assign(sev=rules.regle.map(sev)).drop_duplicates(["user", "day", "sev"])
    for s_name, c_name in (("Critique", "jours_alerte_critique"), ("Moyenne", "jours_alerte_moyenne"),
                           ("Faible", "jours_alerte_faible")):
        detail[c_name] = r_days[r_days.sev == s_name].groupby("user").size().reindex(detail.index).fillna(0).astype(int)
    detail["scenario_cle"] = ins.reindex(detail.index)
    detail = detail.reset_index().sort_values(["rang_if", "user"])
    detail[["s_stat", "s_if", "s_exf"]] = detail[["s_stat", "s_if", "s_exf"]].round(3)
    detail.to_csv(OUT_TABLES / "s4_classement_detail.csv", index=False)

    # --- 3. Psychométrie : apporte-t-elle une information ? (évaluation seulement)
    psy["insider"] = psy["user"].isin(ins.index)
    psy_rows = []
    for trait in "OCEAN":
        auc = roc_auc_score(psy.insider, psy[trait])
        psy_rows.append({"trait": trait,
                         "moyenne_insiders": round(psy.loc[psy.insider, trait].mean(), 1),
                         "moyenne_autres": round(psy.loc[~psy.insider, trait].mean(), 1),
                         "auc": round(auc, 3), "auc_dist_0_5": round(abs(auc - 0.5), 3)})
    pr = pd.DataFrame(psy_rows)
    pr.to_csv(OUT_TABLES / "s4_psychometrie.csv", index=False)
    print("\n" + pr.to_string(index=False))

    # --- 4. Figure : rappel par scénario selon le dispositif, à budget comparable
    show = {
        "Règles critiques (réf. Sprint 3)": "Règles\ncritiques",
        "Règles critiques + moyennes (réf. Sprint 3)": "Règles\ncrit. + moy.",
        "UEBA statistique — 1/jour": "UEBA stat.\n1/jour",
        "UEBA Isolation Forest — 1/jour": "UEBA IForest\n1/jour",
        "UEBA statistique — 5/jour": "UEBA stat.\n5/jour",
        "Hybride : critiques + UEBA statistique — 1/jour": "Hybride\ncrit. + stat. 1/j",
        "Hybride : critiques + UEBA statistique — 5/jour": "Hybride\ncrit. + stat. 5/j",
    }
    d = sc_wide.set_index("detection").loc[list(show)]
    loads = ev.set_index("detection").loc[list(show), "alertes_par_jour"]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = range(len(show))
    for i, (c, lbl) in enumerate(zip(d.columns, ["Scénario 1", "Scénario 2", "Scénario 3"])):
        ax.bar([xi + (i - 1) * 0.27 for xi in x], 100 * d[c], width=0.27, label=lbl)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{lbl}\n({loads[k]:.1f} alerte/j)" for k, lbl in show.items()], fontsize=8.5)
    ax.set_ylim(0, 115)
    ax.set_ylabel("% des insiders détectés")
    ax.set_title("Détection par scénario : règles, UEBA et hybride")
    ax.legend(loc="upper center", ncol=3, fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s4_comparaison_scenarios.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
