# Constats, risques et recommandations

*Audit Insider Threats — DATACORP · Sprint 6 · 6 décembre 2026*

> Détail complet : `constats_recommandations.xlsx` (fiches de constats, carte des risques, recommandations, feuille de route, points à confirmer).
> Code : `src/build_s6_findings.py`. Chiffres : `outputs/tables/` ; tables de synthèse : `s6_constats.csv`, `s6_recommandations.csv`.
> Données : CERT r4.2 — Copyright © 2011 ExactData, LLC, All Rights Reserved.

## 1. Réponse à la question posée

**DATACORP n'est pas aujourd'hui en mesure d'identifier un collaborateur à risque ni une tentative d'exfiltration.** Les 70 insiders de la période ont agi sans être repérés. Aucun canal d'exfiltration n'est fermé : clés USB, web, messagerie personnelle. Et les journaux, pourtant riches, ne sont exploités par aucune alerte.

Ce constat n'est pas une fatalité. Les journaux existants suffiraient à détecter 43 insiders sur 70 avec trois règles simples (0,3 alerte par jour), et 56 sur 70 avec un dispositif hybride (5,1 alertes par jour). Surtout, les signaux humains les plus utiles existent déjà : démissions annoncées, griefs exprimés. Ils restent simplement chez les managers.

## 2. Synthèse des constats

| ID | Constat | P | I | Score | Niveau | Recommandations |
|---|---|---|---|---|---|---|
| C01 | Aucune exploitation des journaux pour détecter les collaborateurs à risque | 4 | 4 | **16** | Critique | RC01, RC11, RC15 |
| C02 | Supports amovibles et copies de fichiers sans aucun contrôle | 4 | 4 | **16** | Critique | RC07, RC13 |
| C03 | Web et messagerie ouverts : sites de fuite, stockage cloud, webmails | 4 | 4 | **16** | Critique | RC01, RC02, RC10, RC13 |
| C04 | Comptes à privilèges et accès aux postes non encadrés | 4 | 4 | **16** | Critique | RC04, RC08 |
| C05 | Aucun circuit manager / RH → sécurité (départs, conflits) | 4 | 3 | **12** | Critique | RC03, RC11, RC15 |
| C06 | Aucune gestion des incidents internes ni retour d'expérience | 4 | 3 | **12** | Critique | RC04, RC15 |
| C09 | Postes non durcis : exécutables et logiciels espions | 3 | 3 | 9 | Élevé | RC01, RC02, RC07, RC09 |
| C11 | Surveillance disproportionnée (RGPD, droit du travail) | 3 | 3 | 9 | Élevé | RC05, RC15 |
| C07 | Cycle de vie des comptes non synchronisé avec les départs | 2 | 4 | 8 | Élevé | RC06 |
| C10 | Journalisation insuffisante pour prouver les faits | 4 | 2 | 8 | Élevé | RC07, RC12 |
| C08 | Activité hors heures non encadrée | 3 | 2 | 6 | Moyen | RC14 |

*P = probabilité, I = impact (1 à 4). Échelle et niveaux : `00_cadrage/methodologie.md` §4. Chaque cotation est justifiée dans la fiche correspondante du classeur.*

Le classeur contient, pour chaque constat : le constat chiffré, le critère (référentiel), la cause, l'impact, les preuves (fichiers de `outputs/`), la justification de la cotation et la cible visée.

## 3. Carte des risques

![Carte des risques](../outputs/figures/s6_carte_risques.png)

Aujourd'hui : **6 risques critiques, 4 élevés, 1 moyen.** Après la feuille de route, la cible est de **8 risques moyens et 3 faibles**. Les risques ne disparaissent pas : un insider déterminé reste possible. Mais la probabilité d'un acte non détecté et l'ampleur des dommages baissent nettement.

## 4. Trois causes communes

Les onze constats ont trois racines communes. Les traiter fait progresser plusieurs constats à la fois.

1. **Aucune gouvernance de la menace interne.** Personne n'est chargé du sujet, et aucun processus ne relie la RH, les managers, la sécurité et le juridique (C01, C05, C06, C11).
2. **Une confiance implicite par défaut.** Tous les canaux sont ouverts et les administrateurs ont tous les droits, sans contrepartie de contrôle (C02, C03, C04, C08, C09).
3. **Une journalisation pensée pour l'archivage, pas pour l'action.** Les journaux sont riches en contenu personnel, mais pauvres en éléments de preuve, et personne ne les lit (C01, C07, C10, C11).

## 5. Recommandations

### Mesures immédiates (0 – 3 mois) — tous les risques critiques ont au moins une mesure immédiate

| ID | Recommandation | Porteur | Effort |
|---|---|---|---|
| RC01 | Activer les règles critiques (site de fuite, keylogger, recherche d'emploi puis pic USB) et traiter leurs alertes le jour même | RSSI | Faible |
| RC02 | Bloquer les catégories web à haut risque ; limiter le stockage cloud au service approuvé | DSI | Faible |
| RC03 | Créer un circuit de signalement managers / RH → sécurité, avec une vigilance renforcée et proportionnée pendant le préavis | DRH + RSSI | Faible |
| RC04 | Réponse aux incidents et retour d'expérience ; en urgence, réinitialiser les comptes usurpés, chercher les keyloggers, imposer l'authentification forte aux cadres et administrateurs | RSSI | Faible |
| RC05 | Mise en conformité : supprimer les profils psychométriques, cesser de journaliser les contenus, conservation ≤ 12 mois, AIPD, information des salariés et du CSE | DPO + DRH | Faible |
| RC07 | Bloquer les supports amovibles pour les 735 collaborateurs qui ne s'en servent pas, et l'exécution depuis un support amovible pour tous ; liste blanche sous 6 mois | DSI | Moyen |

### Court et moyen terme (3 – 18 mois)

| ID | Recommandation | Horizon | Porteur |
|---|---|---|---|
| RC06 | Désactiver les comptes le jour du départ (dès l'annonce pour les administrateurs) | M2 – M6 | DSI + DRH |
| RC08 | Encadrer les comptes à privilèges : comptes distincts, bastion, accès aux postes sur ticket | M3 – M9 | DSI + RSSI |
| RC09 | Durcir les postes : liste blanche applicative ou EDR | M3 – M9 | DSI |
| RC10 | Encadrer la messagerie : webmails personnels, DLP sur les envois externes | M4 – M9 | DSI |
| RC11 | Déployer la détection hybride (règles + analyse comportementale, ≤ 5 alertes par jour), avec rodage et exercices red team | M4 – M12 | RSSI |
| RC12 | Compléter la journalisation pour l'investigation (lacunes J1 – J8, préservation des preuves) | M6 – M12 | DSI + RSSI |
| RC13 | Classifier les données et protéger les plus sensibles (DLP) | M6 – M18 | Métiers + RSSI |
| RC14 | Encadrer l'activité hors heures (astreintes déclarées, signalement de l'inhabituel) | M6 – M9 | RSSI + managers |

### Programme (24 mois)

**RC15 — Formaliser un programme de gestion de la menace interne**, porté par la direction générale. Il comprend un comité pluridisciplinaire, une politique et une charte révisées et présentées au CSE, une sensibilisation de tous les collaborateurs, la formation des managers à reconnaître et remonter les signaux, et des indicateurs trimestriels. Objectif : maturité ≥ 3 sur 5 à 24 mois, contre 0,8 aujourd'hui.

## 6. Feuille de route

![Feuille de route](../outputs/figures/s6_feuille_de_route.png)

Les dépendances principales :
- RC11 (détection hybride) s'appuie sur RC01 (premières règles et analyste en place) et gagne en efficacité avec RC03 (signaux RH) et RC12 (journaux enrichis).
- RC07 et RC10 doivent être précédés d'une information des salariés, prévue dans RC05 et RC15.
- RC08 (bastion) rend les accès des administrateurs aux postes justifiables. Il complète la mesure d'urgence d'authentification forte de RC04.

Chaque recommandation a un indicateur de succès mesurable dans le classeur. Exemples : 100 % des alertes critiques qualifiées en moins de 24 h ; 100 % des départs signalés à la sécurité le jour de l'annonce ; ≥ 80 % des scénarios red team détectés.

## 7. Points à confirmer en entretien

Trois contrôles n'ont pas pu être évalués à partir des journaux : le programme de gestion de la menace interne (P14), la sensibilisation (P15), et les clauses RH et la procédure disciplinaire (P16). Ils sont listés avec les questions à poser dans l'onglet « Points à confirmer ». Une réponse positive pourrait réduire la cotation de C05, C06 et C11. Elle ne changerait rien aux constats techniques.

## 8. Limites

- **Probabilités estimées sur un jeu de données synthétique**, où 7 % des collaborateurs sont des insiders : c'est très au-dessus de la réalité. Les cotations de probabilité doivent être recalibrées sur l'historique d'incidents de DATACORP. Les impacts et les recommandations n'en dépendent pas.
- **Cotations et cibles :** ce sont des jugements d'auditeur, justifiés dans chaque fiche. Les cibles supposent la mise en œuvre complète de la feuille de route.
- **Effort plutôt que coût :** les efforts sont qualitatifs (faible, moyen, élevé). Le chiffrage budgétaire suppose de connaître l'outillage existant de DATACORP.
