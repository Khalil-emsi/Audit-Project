# Évaluation de la détection comportementale (UEBA)

*Audit Insider Threats — DATACORP · Sprint 4 · 6 décembre 2026*

> Code : `src/ueba.py` (écarts et scores), `src/evaluate_ueba.py` (évaluation).
> Résultats : `outputs/tables/s4_*.csv`, `outputs/figures/s4_comparaison_scenarios.png`.
> Données : CERT r4.2 — Copyright © 2011 ExactData, LLC, All Rights Reserved.

## 1. Objectif

Le Sprint 3 a montré que les règles détectent très bien les scénarios à marqueur explicite (scénarios 1 et 3), mais mal le scénario 2 : un collaborateur qui prépare son départ et exfiltre progressivement des données. Ce sprint évalue si une **analyse comportementale** (UEBA, *User and Entity Behavior Analytics*), qui compare chaque collaborateur à lui-même et à ses pairs, fait mieux. Cette approche correspond à la pratique CERT-10 (référence de comportement normal) et au contrôle NIST AC-2(12).

## 2. Démarche

### 2.1 Les écarts mesurés
Pour chaque collaborateur et chaque jour, 50 écarts standardisés sont calculés sur 21 indicateurs d'activité (connexions, horaires, USB, copies de fichiers, courriels, navigation par catégorie) :

| Famille | Comparaison | Ce qu'elle repère |
|---|---|---|
| **Habitude** (21 écarts) | 60 jours précédents de l'utilisateur | Un changement brutal de comportement |
| **Pairs** (21 écarts) | Collaborateurs du même rôle, le même jour | Un comportement anormal pour la fonction |
| **Cumul 14 jours** (8 écarts) | Les 14 derniers jours, comparés aux 60 jours précédents | Une dérive lente et progressive |

Les catégories web « liste de surveillance » (sites de fuite, keyloggers) sont **exclues** : elles relèvent des règles critiques. L'UEBA est donc évaluée sur le comportement seul, puis combinée aux règles (dispositif **hybride**).

### 2.2 Les scores (non supervisés)
| Score | Principe |
|---|---|
| **UEBA statistique** | Somme des dépassements au-delà de 2 σ. Interprétable : chaque alerte est expliquée. |
| **UEBA Isolation Forest** | Algorithme standard de détection d'anomalies, appliqué aux 50 écarts. |
| **UEBA exfiltration (itération 2)** | Score statistique limité aux 11 indicateurs d'exfiltration avant départ décrits par le CERT. |

> **Transparence méthodologique.** Les deux premiers scores ont été conçus et paramétrés **avant** toute évaluation. Le troisième a été conçu **après** l'évaluation des deux premiers, pour tester une approche ciblée. Il a été exécuté une seule fois, sans ajustement, et son résultat est présenté tel quel.

### 2.3 Protocole d'évaluation
Pour comparer à charge de travail égale, on simule un analyste qui traite chaque jour les **K alertes les mieux classées** (K = 1, 2 ou 5). On mesure aussi la capacité à **classer les collaborateurs** du plus au moins risqué (score maximal sur la période).

## 3. Résultats

### 3.1 Détection à charge comparable

| Dispositif | Alertes / jour | Insiders détectés (sur 70) | Scénario 1 | Scénario 2 | Scénario 3 | Personnes signalées |
|---|---|---|---|---|---|---|
| Règles critiques (Sprint 3) | 0,3 | 43 (61 %) | 100 % | 10 % | 100 % | 72 |
| Règles critiques + moyennes (Sprint 3) | 0,9 | 53 (76 %) | 100 % | **43 %** | 100 % | 152 |
| UEBA statistique — 1/jour | 1,0 | 30 (43 %) | 77 % | 17 % | 20 % | 186 |
| UEBA Isolation Forest — 1/jour | 1,0 | 23 (33 %) | 43 % | 3 % | 90 % | 101 |
| UEBA exfiltration (itér. 2) — 1/jour | 1,0 | 17 (24 %) | 53 % | 3 % | 0 % | 174 |
| UEBA statistique — 5/jour | 5,0 | 49 (70 %) | 93 % | 50 % | 60 % | 456 |
| **Hybride : critiques + UEBA stat. — 1/jour** | 1,2 | 48 (69 %) | 100 % | 27 % | 100 % | 218 |
| **Hybride : critiques + UEBA stat. — 5/jour** | 5,1 | **56 (80 %)** | 100 % | **53 %** | 100 % | 468 |

### 3.2 Délai de détection du scénario 2 (le plus difficile)

| Dispositif | Insiders détectés (sur 30) | Délai médian depuis le 1er acte |
|---|---|---|
| Règles critiques + moyennes | 13 | **36 jours** |
| UEBA statistique — 5/jour | 15 | **3 jours** |
| Hybride critiques + UEBA stat. — 5/jour | 16 | **3 jours** |
| *Durée médiane de l'activité malveillante* | | *56 jours* |

### 3.3 Classement des collaborateurs par niveau de risque

| Score | AUC | Insiders parmi les 10 premiers | parmi les 30 premiers | parmi les 70 premiers |
|---|---|---|---|---|
| UEBA statistique | 0,84 | **10 / 10** | **24 / 30** | 27 / 70 |
| **UEBA Isolation Forest** | **0,91** | 9 / 10 | 23 / 30 | **38 / 70** |
| UEBA exfiltration (itér. 2) | 0,79 | **10 / 10** | 22 / 30 | 24 / 70 |

*AUC : probabilité qu'un insider soit classé plus haut qu'un collaborateur ordinaire (0,5 = hasard, 1 = parfait).*

### 3.4 Exemple d'explication fournie à l'analyste
> *Commercial — score 79 : copies vers USB (vs habitude, z = 10) ; copies USB hors heures (vs habitude, z = 10) ; navigation hors heures (vs habitude, z = 10).*

Chaque alerte indique **pourquoi** elle se déclenche, ce qui permet un tri rapide et une décision documentée.

### 3.5 Les données psychométriques n'apportent rien

| Trait | Moyenne insiders | Moyenne autres | AUC |
|---|---|---|---|
| Ouverture (O) | 35,1 | 33,0 | 0,55 |
| Conscienciosité (C) | 32,5 | 30,5 | 0,55 |
| Extraversion (E) | 27,8 | 29,3 | 0,45 |
| Agréabilité (A) | 26,6 | 29,0 | 0,43 |
| Névrosisme (N) | 29,4 | 29,6 | 0,50 |

Aucun trait ne distingue les insiders mieux que le hasard (AUC entre 0,43 et 0,55). **Ces profils sont donc à la fois intrusifs (constat P13) et inutiles pour la détection.** Leur collecte ne peut pas être justifiée par un objectif de sécurité.

## 4. Analyse pour l'audit

1. **L'UEBA n'est pas une solution miracle.** À charge égale (environ 1 alerte par jour), une UEBA générique détecte **moins** d'insiders que des règles bien choisies. Sur 50 indicateurs, le bruit des collaborateurs ordinaires masque le signal. La version ciblée (itération 2) ne fait pas mieux : sans retour d'enquêtes pour calibrer le modèle, cibler à l'aveugle ne suffit pas.
2. **Son apport réel est la rapidité et la priorisation.**
   - **Rapidité :** sur le scénario 2, l'UEBA détecte en médiane **3 jours** après le premier acte, contre 36 jours pour les règles. L'exfiltration peut alors être interrompue avant d'être achevée (activité médiane de 56 jours).
   - **Priorisation :** les trois classements placent 9 ou 10 insiders parmi les 10 premiers collaborateurs, et 22 à 24 parmi les 30 premiers. Isolation Forest classe le mieux sur l'ensemble (AUC 0,91 ; 38 insiders parmi les 70 premiers). C'est un outil efficace pour orienter les enquêtes.
   - **Explicabilité :** chaque alerte statistique est justifiée, ce qui facilite le travail de l'analyste et la défense de la décision (proportionnalité, droit du travail).
3. **Le meilleur dispositif est hybride.** Listes de surveillance et règles critiques pour les marqueurs explicites, UEBA pour les dérives lentes : 80 % des insiders sont détectés à 5 alertes par jour, et le scénario 2 est repéré en 3 jours. Cette charge reste compatible avec un analyste à temps partiel.
4. **La maturité ne vient pas de l'outil.** Les résultats d'une UEBA dépendent de son calibrage : choix des indicateurs, seuils, retours des analystes sur les alertes traitées. DATACORP devra prévoir une **période de rodage** et une boucle d'amélioration. Les exercices de type *red team* sont un moyen de produire des cas étiquetés sans attendre un incident.

## 5. Limites

- **Données synthétiques et proportion d'insiders irréaliste (7 %).** Les précisions seraient plus faibles en production. Le classement et la charge d'alertes restent indicatifs.
- **Une seule configuration testée par score**, pour éviter d'ajuster les paramètres sur la vérité terrain. Un calibrage avec des données étiquetées ferait probablement mieux. Cette marge de progression n'est pas mesurée ici.
- **L'itération 2 a été conçue après avoir vu les résultats.** Elle est présentée pour la transparence, pas comme une performance de référence.
- **Isolation Forest** est entraîné sur la période évaluée (approche non supervisée standard). Un déploiement réel l'entraînerait sur une période antérieure.

## 6. Conclusion sur la capacité de détection (contrôle P11)

| Élément | Constat |
|---|---|
| Dispositif actuel | **Aucun** : ni SIEM, ni règle, ni UEBA, ni alerte (maturité 0) |
| Ce que permettraient les journaux existants | 61 % des insiders détectés avec 3 règles (0,3 alerte par jour) ; 80 % avec un dispositif hybride (5 alertes par jour) |
| Point faible structurel | Le départ avec exfiltration progressive (scénario 2) : au mieux 53 % détectés |
| Prérequis manquants | Catégorisation web (proxy), signaux RH en amont (P12), identification des périphériques (J3), calibrage et retours d'enquêtes |
