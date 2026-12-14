# Audit du dispositif de prévention et de détection des Insider Threats — DATACORP

**Auteurs : Khalil Aaraba et Walid Benhachimi**

Projet 13. DATACORP veut savoir si elle est capable d'identifier un collaborateur au comportement à risque ou une tentative d'exfiltration. L'audit s'appuie sur le *CERT Insider Threat Test Dataset*, release r4.2, de Carnegie Mellon University (SEI) : 1 000 collaborateurs simulés, de janvier 2010 à mai 2011, dont 70 insiders.

- Plan de travail et avancement : [SPRINTS.md](SPRINTS.md)
- Cadrage (lettre de mission, référentiels, méthodologie) : [00_cadrage/](00_cadrage/)

## Livrables

Tous dans [livrables/](livrables/).

| Fichier | Contenu | Produit par |
|---|---|---|
| `rapport_audit.docx` / `.pdf` | Rapport d'audit complet : synthèse, méthode, résultats, 11 constats, recommandations, feuille de route, annexes | `src/build_report.py` |
| `tableau_de_bord.html` | Tableau de bord de détection, autonome (s'ouvre dans un navigateur, sans connexion) : risques, priorisation des collaborateurs, comparaison des dispositifs | `src/build_dashboard.py` |
| `soutenance.pptx` / `.pdf` | Support de soutenance (15 diapositives, notes de l'orateur incluses) | `src/build_slides.py` |
| `constats_recommandations.xlsx` | Registre des constats, cotation des risques, recommandations, points à confirmer | `src/build_s6_findings.py` |
| `matrice_controles_prevention.xlsx` | Matrice des contrôles de prévention et de détection, avec résultats des tests | `src/build_s2_matrix.py` |
| `s2_…`, `s3_…`, `s4_…`, `s6_….md`, `annexe_….md` | Notes de travail de chaque sprint, dictionnaire des données, dossiers d'investigation | rédigées à partir des tableaux |

Le tableau de bord n'est pas inclus dans le dépôt Git (voir [Licence des données](#licence-des-données)) : `python -m src.run_all` le régénère.

## Installation

Python 3.14 (testé sous Windows 11).

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Données

Les données ne sont pas fournies avec le projet (licence, voir plus bas). Téléchargement : https://doi.org/10.1184/R1/12841247.v1

- `r4.2.tar.bz2` → extraire dans `data/raw/r4.2/`
- `answers.tar.bz2` → extraire dans `data/raw/answers/`

## Reproduire l'audit

```powershell
# 1. Charger les CSV bruts dans DuckDB (une fois, environ 1 h) → data/processed/datacorp.duckdb
.venv\Scripts\python.exe -m src.ingest

# 2. Recalculer toutes les analyses et régénérer tous les livrables
.venv\Scripts\python.exe -m src.run_all

# Variantes
.venv\Scripts\python.exe -m src.run_all --ingest          # étape 1 comprise
.venv\Scripts\python.exe -m src.run_all --from rules      # reprendre à une étape
```

Étapes de `run_all`, dans l'ordre : `profile_data` → `prevention` → `features` → `rules` → `evaluate` → `ueba` → `evaluate_ueba` → `investigate` → `build_s2_matrix` → `build_s6_findings` → `build_report` → `build_dashboard` → `build_slides`.

Points à savoir :

- **Résultats identiques d'une exécution à l'autre.** Les requêtes sont triées, les tris pandas sont stables avec départage complet, et l'Isolation Forest est initialisé avec `random_state=42`. Deux exécutions complètes produisent des tableaux `outputs/tables/*.csv` identiques octet pour octet.
- **Chaque chiffre des livrables vient d'un tableau.** Le rapport, le tableau de bord et la soutenance lisent `outputs/tables/` ; aucun chiffre n'y est saisi à la main.
- **Clé de réponses (tables `gt_*`).** Elle sert uniquement à évaluer la détection. Seule exception, documentée dans le rapport : le choix des trois cas d'investigation du Sprint 5 et le marquage des actes avérés dans leurs chronologies.
- **Mémoire.** DuckDB est plafonné à 6 Go et déborde sur disque dans `data/processed/duckdb_tmp/` (voir `src/config.py`). Pour changer le plafond : `$env:DATACORP_DUCKDB_MEMORY = "4GB"` avant de lancer.
- **Word et PowerPoint sont facultatifs.** S'ils sont installés, ils servent (via PowerShell) à mettre à jour le sommaire du rapport et à exporter les deux PDF. Sinon, les `.docx` et `.pptx` sont tout de même produits ; le sommaire se met à jour à l'ouverture dans Word.

## Arborescence

| Dossier | Contenu |
|---|---|
| `00_cadrage/` | Lettre de mission, référentiels, méthodologie |
| `data/raw/` | Données brutes du CERT (non fournies) |
| `data/processed/` | Base DuckDB `datacorp.duckdb` produite par `src.ingest` |
| `src/` | Code de l'analyse et de la génération des livrables |
| `outputs/tables/` | Tableaux de résultats (CSV), source de tous les chiffres |
| `outputs/figures/` | Figures (PNG) reprises dans le rapport et la soutenance |
| `livrables/` | Rapport, tableau de bord, soutenance, classeurs Excel, notes de sprint |

## Licence des données

Le jeu de données CERT est distribué sous la licence d'ExactData, LLC. Elle interdit de redistribuer les données ou de les mettre en ligne, y compris dans un dépôt Git public.

- Elle autorise les travaux dérivés (rapports, articles) qui reproduisent le strict minimum des données. Le dépôt contient donc le code, le rapport, la soutenance, les figures et les tableaux agrégés.
- Ne sont pas versionnés (voir `.gitignore`) : les données brutes, la base DuckDB, le tableau de bord et les tableaux nominatifs ou chronologies d'événements (`outputs/tables/`). `python -m src.run_all` les régénère à partir des données téléchargées.
- Tout extrait brut reproduit porte la mention : *Copyright © 2011 ExactData, LLC, All Rights Reserved.*
- Les données, les personnes et l'entreprise DATACORP sont fictives.
