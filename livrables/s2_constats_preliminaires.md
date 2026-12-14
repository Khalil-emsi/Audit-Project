# Constats préliminaires — Dispositif de prévention

*Audit Insider Threats — DATACORP · Sprint 2 · 5 décembre 2026*

> Détail complet : `matrice_controles_prevention.xlsx` (16 contrôles). Chiffres : `outputs/tables/s2_*.csv`, produits par `src/prevention.py`.
> Données : CERT r4.2 — Copyright © 2011 ExactData, LLC, All Rights Reserved.
> La vérité terrain n'a pas été utilisée dans ce sprint.

## Synthèse

| Statut | Contrôles |
|---|---|
| Existant | **0** |
| Partiel | 4 (P01, P02, P10, P13) |
| Absent | **9** (P03 – P09, P11, P12) |
| Non évaluable (entretiens requis) | 3 (P14 – P16) |
| **Maturité moyenne des contrôles évalués** | **0,8 / 5** |

*Mise à jour du 6 décembre 2026 : P11 (surveillance et corrélation) est passé de « Non évaluable » à « Absent » après les Sprints 3 et 4.*

**Conclusion intermédiaire.** DATACORP ne dispose d'aucune barrière technique sur les canaux d'exfiltration : supports amovibles, messagerie personnelle, stockage cloud et sites de fuite sont tous ouverts. La prévention repose donc uniquement sur la journalisation. Celle-ci existe et couvre toute la population, mais elle n'est exploitée par aucun mécanisme d'alerte visible. La capacité de DATACORP à identifier un collaborateur à risque dépend entièrement de la détection, évaluée aux Sprints 3 et 4.

## Principaux constats

### 1. Les canaux d'exfiltration sont tous ouverts (P05 – P08) — maturité 0 à 1
- **USB :** 265 collaborateurs (26,5 %) utilisent des supports amovibles. Toutes les fonctions sont concernées, y compris celles sans besoin évident : 21 à 29 % dans 7 des 9 fonctions de plus de 30 personnes, davantage chez les administrateurs (42,5 %) et les informaticiens (36,4 %). L'usage ne suit aucune politique d'attribution. 445 581 fichiers ont été copiés, jusqu'à 54 par personne et par jour, sans blocage ni identification du périphérique.
- **Messagerie :** 48 % des messages sortent de l'entreprise ; 802 collaborateurs ont envoyé des pièces jointes vers l'extérieur. Les 1 000 collaborateurs utilisent une messagerie personnelle depuis leur poste.
- **Web :** aucune catégorie à risque n'est filtrée. 883 collaborateurs accèdent à des services de stockage cloud. Un site de fuite a été consulté par 30 collaborateurs (65 visites sur 69 hors heures), et des sites de keyloggers par 10 collaborateurs. Aucune alerte n'est produite.

### 2. Les comptes à privilèges ne sont pas encadrés (P03) — maturité 1
Les 40 administrateurs (ITAdmin) se connectent en médiane sur 619 postes, et 54 % de leurs connexions ont lieu hors heures ouvrées. Il n'existe aucun compte d'administration distinct ni aucune trace d'actions privilégiées. 17 administrateurs sont partis pendant la période : c'est la population au plus fort impact potentiel, et la moins surveillée.

### 3. Le cycle de vie des comptes n'est pas synchronisé avec les RH (P01, P12) — maturité 0 à 1
Sur 155 départs (15,5 % de l'effectif, aucun recrutement), 154 comptes restent utilisés après la sortie de l'annuaire, jusqu'à 31 jours. L'annuaire mensuel ne permet ni de dater un départ, ni de prouver une désactivation le jour même. Aucun signal RH n'existe en amont (démission, préavis) pour renforcer la surveillance pendant la période la plus à risque.

### 4. Aucune restriction horaire (P04) — maturité 1
190 collaborateurs se connectent hors heures, dont 155 entre 0 h et 5 h. 99 collaborateurs ont copié des fichiers sur USB hors heures. Aucune astreinte documentée ne justifie cette activité.

### 5. La journalisation est utile mais insuffisante pour une enquête (P10) — maturité 2
C'est le point le plus solide du dispositif : 5 sources cohérentes, corrélables, sur toute la population. Mais 8 lacunes (J1 – J8) empêchent de prouver une exfiltration : pas de distinction consultation / envoi sur le web, périphériques non identifiés, pièces jointes non décrites, aucun journal d'actions privilégiées.

### 6. Un risque de non-conformité RGPD (P13)
DATACORP détient un profil de personnalité de chaque salarié et journalise le contenu des courriels et des pages web, pendant environ 16 mois. Cela paraît disproportionné (Code du travail L1121-1, minimisation RGPD) et suppose une AIPD et l'information préalable des salariés et du CSE. Aucune preuve n'en a été fournie.

## Limites
- L'absence d'un contrôle est souvent **déduite** de l'absence de blocage dans les journaux. Une confirmation par entretien et par la revue des configurations est recommandée.
- Les données sont synthétiques et contiennent une proportion volontairement élevée d'insiders.
- Le classement des domaines web est établi à partir du nom de domaine, comme le ferait un filtre URL commercial (`s2_web_referentiel_categories.csv`).

## Questions à poser à DATACORP (entretiens complémentaires)
1. Existe-t-il une politique d'usage des supports amovibles et une solution de contrôle des périphériques ?
2. Quel est le processus de départ : qui déclenche la désactivation des comptes, et dans quel délai ?
3. Les administrateurs disposent-ils de comptes distincts et d'un bastion ?
4. Un proxy ou un filtre web est-il déployé ? Avec quelles catégories ?
5. Une AIPD a-t-elle été réalisée sur la journalisation ? Les salariés et le CSE ont-ils été informés ?
6. Pourquoi DATACORP détient-elle des profils psychométriques, et sur quelle base légale ?
