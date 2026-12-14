"""Sprint 4 — Détection comportementale (UEBA), non supervisée.

Pour chaque couple (utilisateur, jour), trois familles d'écarts sont calculées :
  - SELF : écart à la moyenne de l'utilisateur sur les 60 jours précédents ;
  - PEER : écart à la moyenne des collaborateurs du même rôle, le même jour ;
  - WIN  : cumul sur 14 jours comparé à la référence des 60 jours qui précèdent
           cette fenêtre (détecte les dérives lentes).
Écart standardisé : z = (x - moyenne) / (écart-type + 1)  (lissage de +1 pour les compteurs rares).

Deux scores, sans aucune étiquette :
  - S_STAT : somme des dépassements au-delà de 2 σ (score interprétable) ;
  - S_IF   : Isolation Forest sur l'ensemble des écarts.

Les catégories web « liste de surveillance » (fuite, logiciels espions, black hat)
sont volontairement EXCLUES : elles relèvent des règles critiques du Sprint 3.
Tous les paramètres sont fixés a priori ; aucun n'a été ajusté sur la vérité terrain.

Usage : .venv\\Scripts\\python.exe -m src.ueba
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.config import OUT_TABLES, connect
from src.rules import EVAL_START

BASELINE = 60
WINDOW = 14
MIN_ACTIVE_DAYS = 20
Z_CLIP = 10.0
STAT_THRESHOLD = 2.0
SEED = 42

# (colonne, sens) : +1 = une hausse est anormale ; -1 = une baisse est anormale
SELF_FEATURES = [
    ("logons_ah", 1), ("first_logon_h", -1), ("last_act_h", 1), ("pcs", 1),
    ("logons_other_pc", 1), ("usb_connects", 1), ("usb_ah", 1), ("file_copies", 1),
    ("file_ah", 1), ("file_exe", 1), ("file_zip", 1), ("emails", 1), ("emails_ext", 1),
    ("emails_ext_att", 1), ("emails_ah", 1), ("http", 1), ("http_ah", 1),
    ("web_cloud", 1), ("web_torrent", 1), ("web_job", 1), ("web_remote", 1),
]
WIN_FEATURES = ["usb_connects", "file_copies", "file_zip", "file_exe", "web_job",
                "web_cloud", "logons_ah", "emails_ext_att"]

# Itération 2 (conçue APRÈS l'évaluation de l'itération 1, exécutée une seule fois) :
# uniquement les indicateurs d'exfiltration avant départ décrits par le CERT
# (supports amovibles, archives, recherche d'emploi), sur l'utilisateur et en cumul 14 jours.
EXF_FEATURES = ["self_usb_connects", "self_file_copies", "self_file_zip", "self_usb_ah", "self_file_ah",
                "peer_file_copies", "self_web_job",
                "win_usb_connects", "win_file_copies", "win_file_zip", "win_web_job"]

# Libellés lisibles pour les explications d'alerte
LABELS = {
    "logons_ah": "connexions hors heures", "first_logon_h": "arrivée plus tôt que d'habitude",
    "last_act_h": "activité plus tard que d'habitude", "pcs": "nombre de postes utilisés",
    "logons_other_pc": "connexions sur le poste d'un tiers", "usb_connects": "branchements USB",
    "usb_ah": "USB hors heures", "file_copies": "copies vers USB", "file_ah": "copies USB hors heures",
    "file_exe": "copies d'exécutables", "file_zip": "copies d'archives", "emails": "courriels envoyés",
    "emails_ext": "courriels externes", "emails_ext_att": "courriels externes avec PJ",
    "emails_ah": "courriels hors heures", "http": "navigation web", "http_ah": "navigation hors heures",
    "web_cloud": "stockage cloud", "web_torrent": "sites de torrents", "web_job": "sites d'emploi",
    "web_remote": "prise de main à distance",
}


def build_feature_sql() -> str:
    w_self = (f'OVER (PARTITION BY "user" ORDER BY day '
              f"RANGE BETWEEN INTERVAL {BASELINE} DAYS PRECEDING AND INTERVAL 1 DAY PRECEDING)")
    w_win = (f'OVER (PARTITION BY "user" ORDER BY day '
             f"RANGE BETWEEN INTERVAL {WINDOW - 1} DAYS PRECEDING AND CURRENT ROW)")
    w_winbase = (f'OVER (PARTITION BY "user" ORDER BY day '
                 f"RANGE BETWEEN INTERVAL {BASELINE + WINDOW} DAYS PRECEDING "
                 f"AND INTERVAL {WINDOW} DAYS PRECEDING)")
    w_peer = "OVER (PARTITION BY role, day)"

    cols = []
    for f, sign in SELF_FEATURES:
        x = f"coalesce({f}, avg({f}) {w_self})" if f.endswith("_h") else f
        cols.append(f"""
            {sign} * ({x} - avg({f}) {w_self}) / (coalesce(stddev_pop({f}) {w_self}, 0) + 1) AS self_{f},
            {sign} * ({x} - avg({f}) {w_peer}) / (coalesce(stddev_pop({f}) {w_peer}, 0) + 1) AS peer_{f}""")
    for f in WIN_FEATURES:
        cols.append(f"""
            (sum({f}) {w_win} - count(*) {w_win} * avg({f}) {w_winbase})
              / (sqrt(count(*) {w_win}) * coalesce(stddev_pop({f}) {w_winbase}, 0) + 1) AS win_{f}""")
    return f"""
        WITH base AS (SELECT u.*, us.role FROM user_day u JOIN users us USING ("user"))
        SELECT "user", day, role,
               count(*) {w_self} AS active_days_self,
               count(*) {w_winbase} AS active_days_winbase,
               {",".join(cols)}
        FROM base"""


def main() -> None:
    t0 = time.time()
    con = connect()
    df = con.execute(f"""
        SELECT * FROM ({build_feature_sql()})
        WHERE day >= DATE '{EVAL_START}' AND active_days_self >= {MIN_ACTIVE_DAYS}
        ORDER BY "user", day""").df()   # ordre fixe : Isolation Forest sous-échantillonne par position
    feat_cols = [c for c in df.columns if c.startswith(("self_", "peer_", "win_"))]
    X = df[feat_cols].astype(float).fillna(0.0).clip(-Z_CLIP, Z_CLIP).to_numpy()
    print(f"{len(df):,} jours-utilisateurs, {len(feat_cols)} écarts ({time.time() - t0:,.0f} s)")

    # S_STAT : somme des dépassements au-delà de 2 σ (seules les hausses comptent)
    excess = np.clip(X - STAT_THRESHOLD, 0, None)
    df["s_stat"] = excess.sum(axis=1)
    # S_EXF : même calcul, restreint aux indicateurs d'exfiltration (itération 2)
    exf_idx = [feat_cols.index(c) for c in EXF_FEATURES]
    df["s_exf"] = excess[:, exf_idx].sum(axis=1)

    # S_IF : Isolation Forest (score plus élevé = plus anormal)
    iforest = IsolationForest(n_estimators=300, max_samples=4096, random_state=SEED, n_jobs=-1)
    iforest.fit(X)
    df["s_if"] = -iforest.score_samples(X)

    # Explication : les 3 écarts les plus forts du jour
    top3 = np.argsort(-X, axis=1, kind="stable")[:, :3]

    def explain(row_idx: int) -> str:
        parts = []
        for j in top3[row_idx]:
            z = X[row_idx, j]
            if z < STAT_THRESHOLD:
                continue
            fam, feat = feat_cols[j].split("_", 1)
            fam_lbl = {"self": "vs habitude", "peer": "vs pairs", "win": "sur 14 j"}[fam]
            parts.append(f"{LABELS.get(feat, feat)} ({fam_lbl}, z={z:.1f})")
        return " ; ".join(parts)

    df["explication"] = [explain(i) for i in range(len(df))]

    scores = df[["user", "day", "role", "s_stat", "s_if", "s_exf", "explication"]]
    con.execute("CREATE OR REPLACE TABLE ueba_scores AS SELECT * FROM scores")
    con.close()

    desc = scores[["s_stat", "s_if", "s_exf"]].describe(percentiles=[0.5, 0.9, 0.99, 0.999]).T
    print(desc.to_string())
    pd.DataFrame({"ecart": feat_cols}).to_csv(OUT_TABLES / "s4_liste_ecarts.csv", index=False)
    print(f"Terminé en {time.time() - t0:,.0f} s")


if __name__ == "__main__":
    main()
