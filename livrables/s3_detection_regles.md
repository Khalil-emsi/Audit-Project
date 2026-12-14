# Évaluation de la détection par règles

*Audit Insider Threats — DATACORP · Sprint 3 · 5 décembre 2026*

> Code : `src/features.py` (table `user_day`), `src/rules.py` (règles), `src/evaluate.py` (évaluation).
> Résultats : `outputs/tables/s3_*.csv`, `outputs/figures/s3_regles_rappel_charge.png`.
> Données : CERT r4.2 — Copyright © 2011 ExactData, LLC, All Rights Reserved.

## 1. Objectif et démarche

DATACORP ne dispose d'aucun mécanisme d'alerte (constat P11 du Sprint 2). Ce sprint mesure ce qu'une **détection par règles classique**, du type SIEM, aurait permis de repérer avec les journaux existants. Elle simule le premier niveau de maturité qu'une organisation peut mettre en place rapidement.

**Garde-fous méthodologiques**
- Les 11 règles sont tirées des référentiels (CERT, ISO 27001, NIST, MITRE ATT&CK) et des indicateurs cités dans la documentation des données.
- Les seuils sont fixés **avant toute évaluation** : nouveauté par rapport à l'historique de l'utilisateur, ou écart de 3 σ à sa moyenne des 60 jours précédents, avec un plancher fixe.
- Les niveaux de sévérité sont attribués avant l'évaluation. Aucun seuil n'a été modifié après la comparaison avec la clé de réponses.
- Apprentissage : du 2 janvier au 2 mars 2010 (60 jours). Évaluation : du 3 mars 2010 au 17 mai 2011. Aucune activité malveillante n'a lieu pendant l'apprentissage.
- **Un insider est « détecté » seulement si une alerte tombe sur l'un de ses jours d'activité malveillante.** Une alerte un autre jour ne compte pas.

## 2. Les règles

| Règle | Nom | Sévérité | Logique | Référentiel | ATT&CK |
|---|---|---|---|---|---|
| R01 | Connexion hors heures inhabituelle | Faible | Connexion hors 7 h – 19 h, jamais vue dans les 60 jours précédents | NIST AC-2(12), CERT-10 | T1078 |
| R02 | Utilisation USB inhabituelle | Moyenne | Branchement USB, aucun dans les 60 jours précédents | ISO 7.10, NIST MP-7 | T1052.001 |
| R03 | Pic de copies vers USB | Moyenne | Copies ≥ 10 et > moyenne + 3 σ | ISO 8.12, CERT-12 | T1052.001 |
| R04 | USB hors heures inhabituel | Faible | USB hors heures, jamais vu dans les 60 jours précédents | ISO 7.10, CERT-10 | T1052.001 |
| R05 | Consultation d'un site de fuite | **Critique** | Liste de surveillance : catégorie « fuite / divulgation » | ISO 8.23, CERT-12 | T1567 |
| R06 | Consultation d'un site de logiciel espion | **Critique** | Liste de surveillance : catégorie « keyloggers » | ISO 8.23, 8.7 | T1056.001 |
| R07 | Hausse de la recherche d'emploi | Faible | Visites de sites d'emploi ≥ 5 et > moyenne + 3 σ | CERT-4, CERT-13 | — |
| R08 | Recherche d'emploi puis pic de copies USB | **Critique** | R03 dans les 30 jours suivant une R07 | CERT-13, NIST AC-2(13) | T1052.001 |
| R09 | Connexion hors heures sur le poste d'un collègue | Moyenne | Hors rôle ITAdmin | ISO 5.15, CERT-11 | T1078 |
| R10 | Pic d'envois externes avec pièces jointes | Faible | ≥ 5 et > moyenne + 3 σ | ISO 5.14, 8.12 | T1048 |
| R11 | Pic de consultation de stockage cloud | Faible | ≥ 5 et > moyenne + 3 σ | ISO 8.23 | T1567.002 |

## 3. Résultats

### 3.1 Par niveau de dispositif

| Dispositif | Alertes / jour | Utilisateurs signalés | Insiders détectés (sur 70) | Précision (utilisateurs) | Faux positifs (utilisateurs) |
|---|---|---|---|---|---|
| Règles **critiques** (R05, R06, R08) | **0,3** | 72 (7 % du personnel) | **43 (61 %)** | **61 %** | 28 |
| Règles critiques + moyennes | 0,9 | 152 (15 %) | 53 (76 %) | 36 % | 97 |
| **Toutes** les règles | 15,6 | 771 (**77 %**) | 68 (97 %) | 9 % | 702 |

**Lecture.** La courbe est classique : plus on ajoute de règles, plus on détecte, mais au prix d'un bruit qui rend le dispositif inexploitable. Avec toutes les règles, 77 % du personnel est signalé au moins une fois : ce n'est plus de la détection. Le bon compromis opérationnel se situe entre les deux premières lignes : moins d'une alerte par jour, traitable par un seul analyste.

### 3.2 Par scénario de menace (rappel)

| Dispositif | Scénario 1 (30 insiders) | Scénario 2 (30 insiders) | Scénario 3 (10 insiders) |
|---|---|---|---|
| Règles critiques | **100 %** | 10 % | **100 %** |
| Critiques + moyennes | 100 % | 43 % | 100 % |
| Toutes les règles | 100 % | 87 % | 100 % |

### 3.3 Délai de détection (médiane, en jours depuis le premier acte malveillant)

| Dispositif | Scénario 1 | Scénario 2 | Scénario 3 |
|---|---|---|---|
| Règles critiques | 0 | 36 (3 détectés) | 0 |
| Critiques + moyennes | 0 | 36 (13 détectés) | 0 |
| Toutes les règles | 0 | 5,5 (26 détectés) | 0 |
| *Durée médiane de l'activité malveillante* | *7* | *56* | *1* |

### 3.4 Règles individuelles : ce qui fonctionne et ce qui ne fonctionne pas

- **Les règles les plus efficaces sont les plus simples.** Les listes de surveillance R05 (site de fuite) et R06 (keyloggers) détectent tous les insiders des scénarios concernés, le jour même, sans aucun faux positif. Elles reposent uniquement sur une catégorisation web, **qu'un proxy standard fournit et que DATACORP n'a pas** (constat P08).
- **R02 (première utilisation d'USB)** ne signale que des insiders (36 utilisateurs, aucun faux positif), mais l'alerte ne tombe un jour d'acte malveillant que pour 11 d'entre eux : elle précède souvent l'exfiltration. C'est un bon signal **d'alerte précoce**.
- **R03 (pic de copies USB)** est la meilleure règle sur le scénario 2 (43 %), mais elle produit 90 faux positifs.
- **R07 (recherche d'emploi)** détecte 63 % du scénario 2, mais signale 56 % du personnel : la recherche d'emploi est trop courante pour être un signal à elle seule.
- **R10 et R11 (pics de courriels et de stockage cloud)** n'apportent presque rien : beaucoup de bruit, très peu de détections.
- **R09 (poste d'un collègue)** ne détecte aucun insider.

## 4. Analyse pour l'audit

1. **DATACORP aurait pu détecter 61 % des insiders avec trois règles simples**, pour une charge de 0,3 alerte par jour. Elle n'en a aucune. Cette absence est le **principal écart** du dispositif de détection.
2. **Les scénarios 1 et 3 sont détectés immédiatement**, parce qu'ils passent par des sites que toute liste de surveillance repère. Les règles critiques reposent toutefois sur une condition que DATACORP ne remplit pas : la catégorisation du trafic web.
3. **Le scénario 2 est le vrai point faible.** Il correspond au cas le plus fréquent selon le CERT : un collaborateur qui prépare son départ et emporte des données sur une clé USB. Il passe largement inaperçu avec les règles. Les signaux existent (recherche d'emploi, puis hausse progressive des copies USB), mais ils sont **graduels et individuellement banals**, alors que les règles raisonnent jour par jour et signal par signal. Les règles critiques en détectent 3 sur 30, en médiane 36 jours après le début des faits, sur une activité qui dure 56 jours.
4. **Les règles à seuil fixe ne suffisent pas pour un comportement qui dérive lentement.** Il faut une approche qui **cumule les signaux faibles dans le temps** et **compare chaque collaborateur à lui-même et à ses pairs**. C'est l'objet du Sprint 4 (UEBA).

## 5. Limites

- **Précisions surestimées.** La proportion d'insiders est de 7 % ici, contre une fraction de pour cent dans une entreprise réelle. Pour une même règle, le nombre de faux positifs par insider serait beaucoup plus élevé en production. La charge d'alertes par jour, elle, reste représentative.
- **Données synthétiques.** Dans le scénario 1, la visite d'un site de fuite est un marqueur explicite. Un attaquant réel l'éviterait, ce qui réduirait l'efficacité de R05.
- **Classement web établi à partir du nom de domaine**, comme le ferait un filtre commercial (voir Sprint 2).

## 6. Impact sur la matrice de contrôles

Le contrôle **P11 (surveillance et corrélation)** reste « Non évaluable » jusqu'au Sprint 4. Les éléments déjà établis :
- aucun mécanisme d'alerte n'existe ;
- des règles simples, déployables rapidement, auraient permis une détection significative (61 % des insiders, 0,3 alerte par jour) ;
- le scénario de départ avec exfiltration USB exige une approche comportementale.
