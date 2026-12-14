"""Reconstruit toute l'analyse et tous les livrables, dans l'ordre des sprints.

L'ingestion (src.ingest, environ 1 h) est exclue par défaut : la base DuckDB
data/processed/datacorp.duckdb doit déjà exister. Ajouter --ingest pour la refaire.

Usage :
  .venv\\Scripts\\python.exe -m src.run_all              # analyse + livrables
  .venv\\Scripts\\python.exe -m src.run_all --ingest     # tout, depuis les CSV bruts
  .venv\\Scripts\\python.exe -m src.run_all --from rules # reprendre à une étape
"""
from __future__ import annotations

import argparse
import importlib
import time

STEPS = [
    ("ingest", "Sprint 1 — chargement des CSV dans DuckDB"),
    ("profile_data", "Sprint 1 — profil et qualité des données"),
    ("prevention", "Sprint 2 — tests des contrôles de prévention"),
    ("features", "Sprints 3-4 — indicateurs par utilisateur et par jour"),
    ("rules", "Sprint 3 — règles de détection"),
    ("evaluate", "Sprint 3 — évaluation des règles"),
    ("ueba", "Sprint 4 — scores comportementaux"),
    ("evaluate_ueba", "Sprint 4 — évaluation UEBA et hybride"),
    ("investigate", "Sprint 5 — investigations de cas"),
    ("build_s2_matrix", "Sprint 2 — matrice des contrôles (mise à jour S3-S5)"),
    ("build_s6_findings", "Sprint 6 — constats, risques, recommandations"),
    ("build_report", "Sprint 7 — rapport d'audit (Word)"),
    ("build_dashboard", "Sprint 7 — tableau de bord (HTML)"),
    ("build_slides", "Sprint 7 — support de soutenance (PowerPoint)"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ingest", action="store_true", help="refaire aussi l'ingestion des CSV bruts")
    ap.add_argument("--from", dest="start", default=None, help="étape de reprise")
    args = ap.parse_args()
    names = [n for n, _ in STEPS]
    steps = STEPS if args.ingest else STEPS[1:]
    if args.start:
        steps = STEPS[names.index(args.start):]
    t_all = time.time()
    for name, label in steps:
        t0 = time.time()
        print(f"\n=== {label} (src.{name})", flush=True)
        importlib.import_module(f"src.{name}").main()
        print(f"--- {name} : {time.time() - t0:,.0f} s", flush=True)
    print(f"\nTerminé en {(time.time() - t_all) / 60:,.1f} min")


if __name__ == "__main__":
    main()
