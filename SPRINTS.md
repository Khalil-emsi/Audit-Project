# Projet 13 — Audit du dispositif de prévention et de détection des Insider Threats

**Client (fictif) :** DATACORP
**Demande :** évaluer la capacité de DATACORP à identifier un collaborateur présentant un comportement à risque ou une tentative d'exfiltration.
**Données :** CERT Insider Threat Test Dataset (CMU SEI), https://doi.org/10.1184/R1/12841247.v1
**Version retenue :** r4.2 (environ 1 000 utilisateurs, 70 insiders malveillants, 3 scénarios). C'est la version la plus utilisée dans la littérature, ce qui permet de comparer nos résultats.

---

## Principes de travail

- Tout se trouve dans `X:\Audit`. On avance d'un sprint à la fois et chaque sprint se termine par un livrable vérifiable.
- **Livrables en français** (rapport, matrices, soutenance). Le code et ses commentaires peuvent rester en anglais.
- **Clé de réponses (`answers`)** : elle sert **uniquement à l'évaluation**, jamais à construire les détections. Sinon, les résultats de l'audit ne valent rien.
- Les données sont synthétiques. Le rapport traite tout de même la conformité RGPD / CNIL de la surveillance des salariés, un point attendu dans un audit en France.

## Structure du dossier (créée au Sprint 0)

```
X:\Audit
├── SPRINTS.md            ← ce plan
├── 00_cadrage\           ← lettre de mission, périmètre, référentiels
├── data\raw\             ← archives CERT (non versionnées)
├── data\processed\       ← fichiers parquet / DuckDB
├── notebooks\            ← exploration et analyses
├── src\                  ← code réutilisable (chargement, features, règles, modèles)
├── outputs\figures\      ← graphiques
├── outputs\tables\       ← résultats chiffrés
└── livrables\            ← rapport d'audit, annexes, slides
```

---

## Sprint 0 — Cadrage et mise en place
**Objectif :** définir ce que l'on audite, selon quels référentiels, et préparer l'environnement.
- Lettre de mission : contexte, objectifs, périmètre, hors périmètre, hypothèses.
- Référentiels :
  - CERT *Common Sense Guide to Mitigating Insider Threats* (les pratiques recommandées)
  - ISO/IEC 27001:2022 Annexe A (5.15, 5.18, 6.1, 6.4, 6.5, 7.10, 8.12, 8.15, 8.16…)
  - NIST SP 800-53 (PM-12 Insider Threat Program, AU, AC, AT-2(2))
  - MITRE ATT&CK, techniques d'exfiltration (T1052, T1567, T1048)
- Méthodologie : collecte des preuves → tests → constats → cotation des risques → recommandations.
- Environnement : dossiers, git, environnement Python (pandas, duckdb, scikit-learn, matplotlib).

**Livrables :** `00_cadrage/lettre_de_mission.md`, `00_cadrage/referentiels.md`, projet initialisé.

## Sprint 1 — Acquisition et compréhension des données
**Objectif :** savoir précisément ce que DATACORP journalise.
- Télécharger r4.2 et `answers.tar.bz2`, vérifier l'intégrité, extraire, lire le readme.
- Convertir les CSV en Parquet / DuckDB (`http.csv` est très volumineux).
- Dictionnaire de données : `logon`, `device`, `file`, `email`, `http`, `psychometric`, `LDAP`.
- Qualité des données : volumes, période couverte, valeurs manquantes, doublons.
- Correspondance **source de log → contrôle de sécurité → question d'audit**.

**Livrables :** `data/processed/datacorp.duckdb`, `livrables/annexe_dictionnaire_donnees.md`, `src/ingest.py`, `src/profile_data.py` (remplace le notebook d'exploration : reproductible en une commande), `outputs/tables/s1_*.csv`, `outputs/figures/s1_*.png`.

## Sprint 2 — Audit du dispositif de prévention
**Objectif :** déduire des journaux quels contrôles préventifs existent, et s'ils sont efficaces.
- Gestion des accès et du cycle de vie RH : les comptes des salariés partis (LDAP) restent-ils actifs ? Y a-t-il des connexions après le départ ?
- Supports amovibles : l'USB est-il autorisé à tous ? Quelle est la fréquence d'utilisation, et par qui ?
- Horaires : volume d'activité hors des heures ouvrées et le week-end.
- Postes partagés : connexions sur les PC d'autres utilisateurs.
- Navigation : accès à des sites à risque (cloud storage, job search, sites de fuite) ; y a-t-il un filtrage ?
- Messagerie : envois vers l'extérieur avec pièces jointes.
- Évaluation de chaque contrôle : *existant / partiel / absent* et niveau de maturité.

**Livrables :** `livrables/matrice_controles_prevention.xlsx` et constats préliminaires.

## Sprint 3 — Détection par règles (approche « SIEM »)
**Objectif :** mesurer ce qu'une détection classique, à base de règles, aurait repéré.
- 6 à 10 règles, chacune avec sa justification (le référentiel qu'elle applique), par exemple :
  - connexion hors des heures ouvrées sur un poste inhabituel ;
  - première utilisation d'une clé USB, puis pic d'activité USB ;
  - consultation de sites de recherche d'emploi, puis activité USB ou cloud ;
  - envoi vers wikileaks ou un stockage cloud ;
  - courriels externes avec pièces jointes en volume anormal.
- Évaluation contre la clé de réponses : précision, rappel, faux positifs par jour, délai de détection.

**Livrables :** `src/rules.py`, `outputs/tables/eval_regles.csv`, analyse des résultats.

## Sprint 4 — Détection comportementale (UEBA)
**Objectif :** évaluer une approche par anomalies comportementales et la comparer aux règles.
- Features par utilisateur et par jour : connexions, USB, fichiers, courriels, catégories web, activité hors heures, écarts à la base de référence de l'utilisateur et de ses pairs (même rôle ou service).
- Modèles non supervisés : Isolation Forest et score z par rapport aux pairs, avec le profil psychométrique (OCEAN) en contexte.
- Score de risque par utilisateur, et liste priorisée pour un analyste.
- Comparaison règles / UEBA / combinaison : courbes précision-rappel, top-K.

**Livrables :** `src/features.py`, `src/ueba.py`, `outputs/tables/eval_ueba.csv`, figures.

## Sprint 5 — Investigations de cas
**Objectif :** montrer la capacité d'investigation, une partie concrète de l'audit.
- Un cas par scénario (r4.2 en contient 3) : reconstruction de la chronologie, éléments de preuve, signaux faibles manqués.
- Ce qui a été détecté, quand, et à quel moment cela aurait pu l'être.

**Livrables :** `livrables/annexe_investigations.md` avec les chronologies en figure, `src/investigate.py`, `outputs/tables/s5_*.csv`, `outputs/figures/s5_*.png`.

## Sprint 6 — Constats, risques et recommandations
**Objectif :** transformer l'analyse en conclusions d'audit.
- Fiches de constats : constat, critère (référentiel), cause, impact, preuve.
- Cotation des risques (probabilité × impact) et carte des risques.
- Recommandations priorisées : quick wins, moyen terme, programme Insider Threat (gouvernance, RH, DLP, UEBA, sensibilisation, cadre RGPD/CNIL et charte informatique).
- Feuille de route de remédiation.

**Livrables :** `livrables/constats_recommandations.xlsx`, `livrables/s6_constats_recommandations.md`, `src/build_s6_findings.py`, carte des risques et feuille de route (`outputs/figures/s6_*.png`).

## Sprint 7 — Livrables finaux
- Rapport d'audit (Word) : synthèse pour la direction, contexte, méthodologie, constats, recommandations, annexes.
- Tableau de bord de détection (HTML).
- Support de soutenance (PowerPoint).
- Relecture finale, contrôle de cohérence et reproductibilité (README, `requirements.txt`).

**Livrables :** `livrables/rapport_audit.docx` et `.pdf`, `livrables/tableau_de_bord.html`, `livrables/soutenance.pptx` et `.pdf` ; `src/build_report.py`, `src/build_dashboard.py`, `src/build_slides.py`, `src/run_all.py` (reconstruction complète) ; `README.md`, `requirements.txt` (versions figées).

---

## Suivi

| Sprint | Sujet | Statut |
|---|---|---|
| 0 | Cadrage et mise en place | ✅ Terminé (5 déc. 2026) |
| 1 | Données | ✅ Terminé (5 déc. 2026) |
| 2 | Prévention | ✅ Terminé (5 déc. 2026) |
| 3 | Détection par règles | ✅ Terminé (5 déc. 2026) |
| 4 | UEBA | ✅ Terminé (6 déc. 2026) |
| 5 | Investigations | ✅ Terminé (6 déc. 2026) |
| 6 | Constats et recommandations | ✅ Terminé (6 déc. 2026) |
| 7 | Livrables finaux | ✅ Terminé (6 déc. 2026) |
