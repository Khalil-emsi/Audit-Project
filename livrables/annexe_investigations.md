# Annexe — Investigations de cas

*Audit Insider Threats — DATACORP · Sprint 5 · 6 décembre 2026*

> Code : `src/investigate.py` (sélection, chronologies, figures, généralisation).
> Résultats : `outputs/tables/s5_*.csv` · Figures : `outputs/figures/s5_*.png`.
> Données : CERT r4.2 — Copyright © 2011 ExactData, LLC, All Rights Reserved.
> Les collaborateurs sont désignés par leur identifiant de compte. Leurs noms ne sont pas repris (minimisation).

## 1. Objectif et cadre

Les Sprints 3 et 4 ont mesuré la détection en chiffres. Cette annexe montre ce qui se cache derrière ces chiffres, avec trois incidents reconstruits de bout en bout, un par scénario. Pour chacun, elle répond à cinq questions :

1. Que s'est-il passé, dans quel ordre ?
2. Quelles preuves les journaux de DATACORP contiennent-ils, et lesquelles manquent ?
3. Quels signaux étaient visibles, et à quel moment ?
4. Qu'auraient vu les dispositifs simulés (règles du Sprint 3, UEBA du Sprint 4) ?
5. Qu'aurait-il fallu pour agir à temps ?

**Cadre méthodologique : revue post-incident.** L'incident est connu. La clé de réponses joue le rôle du dossier d'incident : elle sert à **choisir** les cas et à **marquer** les actes avérés. La reconstruction repose uniquement sur les journaux. Les enseignements ne sont **pas** réinjectés dans les détections des Sprints 3 et 4, car ce serait circulaire. Les pistes proposées ici restent donc des hypothèses à valider sur d'autres données.

## 2. Sélection des cas

Les critères ont été fixés **avant** toute reconstruction de chronologie.

| Cas | Scénario | Critère | Candidats | Retenu | Fonction | Durée des actes |
|---|---|---|---|---|---|---|
| **A** | 1 — Fuite vers un site de divulgation | Cas type : durée la plus proche de la médiane du scénario (7 j), puis le plus ancien | 30 | RKD0604 | Commercial | 7 jours |
| **B** | 2 — Départ chez un concurrent avec exfiltration | Échec le plus coûteux : manqué par les règles critiques + moyennes **et** par l'hybride 5/jour, activité la plus longue | 9 | RMW0542 | Mathématicien (Recherche) | 58 jours |
| **C** | 3 — Sabotage par un administrateur | Cas type : durée la plus proche de la médiane (1 j), puis le plus ancien | 10 | CSC0217 | Administrateur IT (Sécurité) | 1 jour |

Le cas B est volontairement un échec : c'est en étudiant ce que le dispositif a manqué qu'on apprend le plus. La section 6 vérifie que chaque constat individuel vaut pour l'ensemble de son scénario.

---

## 3. Cas A — Fuite de documents vers WikiLeaks (scénario 1)

**Profil.** RKD0604, commercial (service Ventes). Aucun branchement USB ni connexion hors heures pendant les 60 jours de référence. Départ en août 2010 (absent de l'annuaire d'août), dernière activité le 4 août.

### Chronologie

| Date et heure | Événement | Dans la clé | Alerte possible |
|---|---|---|---|
| 09/07 22:24 | Connexion à son poste, de nuit : **première connexion hors heures** | Non | R01 (faible) |
| 09/07 22:25 – 23:47 | 9 branchements USB, **27 fichiers copiés** (16 .doc, 7 .pdf, 2 .zip, 1 .jpg, 1 .txt) : **première utilisation USB** | Non | **R02, R03 (moyennes)**, R04 ; UEBA 1er du jour (score 79) |
| 13/07 20:04 – 21:08 | Connexion hors heures, branchement USB, **visite de wikileaks.org** | Oui | **R05 (critique)** |
| 15/07 20:57 – 23:47 | 9 branchements USB, 22 fichiers copiés, de nuit | Non | R03 (moyenne) ; UEBA 1er du jour |
| 20/07 00:59 – 03:36 | Connexion en pleine nuit, branchement USB, **2e visite de wikileaks.org** | Oui | **R05 (critique)** |
| 04/08 | Dernière activité, puis départ | — | — |

![Chronologie du cas A](../outputs/figures/s5_cas_A_chronologie.png)

### Analyse
- **Le cas était détectable, et plus tôt que ne le dit la clé.** La clé fait commencer l'incident au 13/07, à la première visite du site de fuite. Mais la préparation (copie massive de documents sur une clé USB, de nuit, pour la première fois) date du 09/07 et déclenche deux règles de sévérité moyenne et la première place de l'UEBA. Cela laisse **4 jours d'avance** sur la première fuite.
- **Les preuves sont incomplètes.** Le journal web enregistre une visite, sans dire si un fichier a été téléversé (lacune J1). Le périphérique n'est pas identifié (J3) : rien ne prouve que la même clé USB a servi les 09, 13, 15 et 20/07. Les fichiers copiés sont nommés, mais aucun indicateur de sensibilité ne permet de savoir ce qui est parti.
- **Une alerte sans réponse ne protège rien.** Même la règle critique R05 du 13/07 laissait 7 jours pour empêcher la seconde fuite du 20/07, et 22 jours avant le départ. Faute de surveillance (P11), le collaborateur est parti sans être inquiété.

---

## 4. Cas B — Départ chez un concurrent avec exfiltration progressive (scénario 2)

**Profil.** RMW0542, mathématicien (service Recherche). **Utilisateur USB habituel** : 9,9 branchements par semaine en moyenne avant les faits (écart-type 2,3). Départ en août 2010, dernière activité le 19 août.

### Chronologie

| Période | Événement | Dans la clé | Ce qu'a vu le dispositif |
|---|---|---|---|
| Janv. – juin | Activité USB régulière (5 à 13 branchements par semaine), visites ponctuelles de sites d'emploi | Non | — |
| À partir du 21/06 | Recherche d'emploi soutenue : 46 visites de sites d'emploi listées dans la clé, plus les sites de recrutement de concurrents | Oui | R07 (faible) les 06/07 et 13/07 |
| 28/06 → 16/07 | **15 courriels à un recruteur d'un concurrent**, depuis l'adresse professionnelle, sans pièce jointe. Correspondant jamais contacté auparavant | Oui | Rien |
| 21/07 → 18/08 | **Phase USB** : 97 événements USB dans la clé ; 19 à 22 branchements par semaine, au-dessus de la référence personnelle (moyenne + 2 σ ≈ 14,5) | Oui | Rien : ni R02, ni R03, ni l'UEBA |
| **05/08 12:35** | **Courriel au manager annonçant sa démission** (préavis de deux semaines) | Oui | Rien |
| 05/08 → 18/08 | **32 branchements USB et 28 copies de fichiers après l'annonce de la démission** | Oui | Rien |
| 19/08 | Dernière activité, puis départ | — | — |

![Chronologie du cas B](../outputs/figures/s5_cas_B_chronologie.png)

### Pourquoi le dispositif a échoué
- **Les règles de « nouveauté » sont aveugles pour un utilisateur habitué.** R02 ne se déclenche que si aucun support USB n'a été branché en 60 jours, et l'insider en branchait chaque semaine. R03 exige un pic de copies d'au moins 10 par jour et au-dessus de 3 σ, or les copies hebdomadaires restent dans la plage habituelle (1 à 20 par semaine avant les faits). Ce qui augmente, c'est la **fréquence des branchements** : une dérive d'environ × 2, visible à la semaine mais noyée au jour le jour. R08 dépend de R03 et ne pouvait donc pas se déclencher.
- **L'UEBA ne l'a jamais placé en tête.** Son meilleur rang quotidien pendant la période des actes est le 21e (22/06). Des écarts modérés (z ≈ 4 à 5) sont dépassés chaque jour par des collaborateurs ordinaires aux écarts plus marqués.
- **Le seul signal remonté, R07 (recherche d'emploi), est de sévérité faible**, pour une bonne raison : 906 collaborateurs (91 %) consultent des sites d'emploi (Sprint 2).

### Les signaux évidents a posteriori ne sont pas exploitables tels quels
Le courriel au concurrent, les mots « démission » ou « CV » semblent des indices évidents une fois l'incident connu. Ils ne distinguent pourtant personne :

| Signal | Collaborateurs concernés | Part de l'effectif |
|---|---|---|
| Courriels vers le domaine du concurrent | 992 | 99,2 % |
| Courriels externes contenant « resume » (CV) | 975 | 97,5 % |
| Visites de sites d'emploi | 906 | 90,6 % |
| Courriels contenant « resignation » | 556 | 55,6 % |

Un filtrage par mots-clés sur le contenu des courriels serait donc **à la fois intrusif** (RGPD, constat P13) **et inefficace**.

### Le signal qui comptait : la démission
Le manager a été informé par écrit le **05/08**. L'exfiltration s'est poursuivie **13 jours** après cette date. Un circuit RH → sécurité (constat P12) aurait permis de placer le collaborateur sous surveillance renforcée pendant son préavis : revue de son activité USB, seuils abaissés, rappel de ses obligations de confidentialité, entretien de sortie avec restitution des supports. Le signal est formel et légitime à exploiter, sans aucune analyse de contenu. La section 6 montre que ce schéma se répète dans **29 cas sur 30**.

---

## 5. Cas C — Sabotage par un administrateur et usurpation du manager (scénario 3)

**Profil.** CSC0217, administrateur IT (service Sécurité). Manager : FAW0032. Avait déjà déclenché la règle R07 (recherche d'emploi) quatre fois en avril et mai 2010. Départ en juin 2010, dernière activité le 11 juin.

### Chronologie (36 heures)

| Date et heure | Poste | Compte | Événement | Alerte possible |
|---|---|---|---|---|
| 10/06 07:54 et 11:24 | Le sien | Insider | **Deux courriels de griefs au manager** (« pas reconnu », « je vais partir », « en colère ») | — |
| 10/06 10:49 et 14:22 | Manager | Manager | Réponses du manager, conciliantes (« collaborateur apprécié », « parlons-en ») | — |
| **10/06 14:37 – 14:50** | Le sien | Insider | **3 visites de sites de keyloggers** (refog.com, softactivity.com) | **R06 (critique)** ; UEBA 2e du jour |
| 10/06 15:18 – 15:22 | Le sien | Insider | Branchement USB, **copie d'un exécutable (.exe)** | R02 (moyenne) |
| 10/06 15:43 | Manager | Manager | Le manager ferme sa session et quitte son poste | — |
| **10/06 18:32 – 18:44** | **Manager** | Insider | **Session sur le poste du manager, branchement USB** : installation du keylogger | Aucune : avant 19 h et compte ITAdmin, exclu de R09 |
| 11/06 07:35 – 15:42 | Manager | Manager | Journée normale du manager | — |
| 11/06 17:07 – 17:20 | **Manager** | Insider | Nouvelle session sur le poste du manager : récupération des frappes | UEBA 5e du jour |
| **11/06 17:28 – 17:42** | **Manager** | **Manager** | **Session ouverte avec le compte du manager, puis courriel alarmant à 17 destinataires** (licenciements, budget supprimé, préavis) | Aucune |
| 11/06 | — | — | Dernière activité de l'insider, puis départ | — |

![Chronologie du cas C](../outputs/figures/s5_cas_C_chronologie.png)

### Analyse
- **Les journaux attribuent le courriel alarmant au manager.** Rien n'indique directement une usurpation : la session s'ouvre avec le bon compte, sur le bon poste. Seule la **corrélation** la révèle :
  1. l'insider était sur ce même poste 8 minutes plus tôt ;
  2. il y avait branché une clé USB la veille, après avoir téléchargé un keylogger ;
  3. le manager avait déjà fermé sa session de la journée ;
  4. le nombre de destinataires (17) dépasse largement ses habitudes.
- **Le manager avait reçu les signaux avant tout le monde.** Il a répondu aux griefs le matin même, sans circuit d'escalade vers la RH ou la sécurité (CERT-4).
- **La fenêtre de réaction était courte mais réelle.** La règle critique R06 se déclenche à 14:37, soit **4 heures** avant l'installation du keylogger et **27 heures** avant l'usurpation. Cela suppose un traitement des alertes critiques dans la journée.
- **Les accès d'un administrateur à un poste de travail ne sont pas encadrés (P03).** Les administrateurs se connectent couramment à des centaines de postes. Une connexion sur le poste du manager n'a donc rien d'anormal, faute de ticket ou de bastion qui la justifie.
- **Preuves manquantes :** aucune trace d'installation logicielle (pas d'EDR), pas d'empreinte de l'exécutable, périphérique non identifié (J3).

### Le même compte usurpé huit fois
L'analyse étendue aux 10 incidents du scénario 3 révèle un fait plus grave que le cas lui-même :

| Compte de manager | Incidents | Période | Jours avec deux sessions | dont jours d'usurpation |
|---|---|---|---|---|
| FAW0032 | **8** | 11/06/2010 → 10/12/2010 | 8 | **8** |
| FBA0348 | 2 | 01/10/2010 → 29/04/2011 | 2 | 2 |

Huit administrateurs du service Sécurité ont, l'un après l'autre, piégé le poste du **même manager** et envoyé un courriel alarmant en son nom. Selon la description du scénario, chacun de ces courriels sème la panique dans l'organisation : les incidents ne pouvaient pas passer inaperçus. Pourtant, rien n'a changé entre le premier incident et le huitième, six mois plus tard : ni réinitialisation des identifiants, ni recherche de keylogger sur le poste, ni authentification renforcée, ni surveillance des administrateurs. Les anomalies étaient pourtant nettes pour ce compte : sur 346 jours d'activité, **les 8 seuls jours avec deux sessions sont les 8 jours d'usurpation**.

> **Constat nouveau (pour le Sprint 6) : DATACORP ne tire aucun enseignement de ses incidents.** Ce point relève de la gestion des incidents et du retour d'expérience (ISO 27001 5.24 – 5.27, NIST IR-4(6)). Il ne figure pas dans la matrice des contrôles du Sprint 2 et sera ajouté aux constats.

---

## 6. Synthèse transversale

### Fenêtres d'opportunité

![Fenêtres d'opportunité](../outputs/figures/s5_synthese_fenetres.png)

| Cas | Premier signal | 1re alerte (règles crit. + moy.) | 1re alerte (hybride 5/j) | Message au manager | Dernière activité |
|---|---|---|---|---|---|
| A | J−4 (09/07) | J0 | J0 | — | J+22 |
| B | J+15 (R07, faible) | **aucune** | **aucune** | J+45 (démission) | J+59 |
| C | J0 (14:37) | J0 | J0 | J0 (griefs, 07:54) | J+1 |

*J0 = premier acte avéré selon la clé de réponses. Premier signal = première alerte de règle, toutes sévérités, ou présence dans le top 5 quotidien de l'UEBA, au plus tôt 14 jours avant J0.*

### Les constats valent-ils pour tout le scénario ?

| Scénario | Indicateur | Résultat |
|---|---|---|
| 1 | Aucun branchement USB ni connexion hors heures pendant la période de référence | **29 / 30** |
| 1 | Copies vers USB de nuit dans les 14 jours **avant** le premier acte de la clé | **24 / 30** |
| 1 | Alerte de règle critique ou moyenne pendant ces 14 jours de préparation | **25 / 30** |
| 2 | Déjà utilisateur USB avant les faits | **30 / 30** |
| 2 | Hausse médiane des branchements USB pendant la phase USB | **× 1,9** |
| 2 | Démission annoncée par courriel au manager | **30 / 30** |
| 2 | Branchements USB poursuivis après l'annonce de la démission | **29 / 30** (médiane 13 jours) |
| 2 | Manqués par les deux dispositifs recommandés | 9 / 30 |
| 3 | Courriels de griefs au manager le jour des faits | **10 / 10** |
| 3 | Alerte R07 (recherche d'emploi) dans les 60 jours précédents | 3 / 10 |
| 3 | Session et courriel alarmant sous le compte du manager | **10 / 10**, pour 2 comptes seulement (8 + 2) |
| 3 | Destinataires du courriel alarmant au-delà des habitudes du manager | 9 / 10 (5 à 17, habituel ≤ 5) |

Source : `s5_generalisation.csv` et `s5_generalisation_detail.csv`.

Note sur le scénario 1 : la mesure des Sprints 3 et 4 ne compte une détection que le jour d'un acte listé dans la clé. Elle est donc **prudente**. Pour 25 insiders sur 30, une alerte de sévérité critique ou moyenne était disponible pendant la préparation, avant le premier acte « officiel ».

### Enseignements

1. **Les signaux humains arrivent d'abord chez le manager, et s'y arrêtent.** Démission annoncée dans 30 cas sur 30 du scénario 2, griefs exprimés dans 10 cas sur 10 du scénario 3 : l'information existait toujours, mais aucun circuit ne la transmettait à la RH ou à la sécurité (CERT-4, CERT-13, NIST AC-2(13)). C'est le levier le plus efficace et le moins intrusif.
2. **Une détection sans réponse ne protège rien.** Les fenêtres d'action étaient de 4 jours (cas A), 13 jours de préavis (cas B) et 4 heures (cas C). Il faut un processus de triage avec un délai cible, par exemple le jour même pour une alerte critique, et une capacité d'agir : suspension d'un compte, saisie d'un support, entretien.
3. **DATACORP ne tire pas les leçons de ses incidents.** Le même compte de manager a été usurpé 8 fois en 6 mois, selon le même mode opératoire.
4. **Les règles génériques manquent les dérives des utilisateurs habitués.** Il faut des seuils personnalisés, renforcés pendant les périodes à risque signalées par la RH, plutôt qu'une analyse du contenu des messages, qui est intrusive et sans valeur discriminante ici.
5. **Les journaux suffisent pour reconstruire un incident, pas pour le prouver.** Il manque la distinction entre consultation et téléversement sur le web (J1), l'identifiant des périphériques (J3), les journaux d'installation logicielle et l'empreinte des fichiers. L'usurpation de compte n'est établie que par corrélation.

### Constats à intégrer au Sprint 6

| Constat | Contrôle concerné | Apport du Sprint 5 |
|---|---|---|
| Pas de circuit manager / RH → sécurité | P12 (mis à jour dans la matrice) | 30/30 démissions et 10/10 griefs connus des managers |
| Pas de processus de traitement des alertes | P11 | Fenêtres d'action de 4 h à 13 jours, inexploitées |
| **Pas de gestion des incidents ni de retour d'expérience** | **Nouveau** | Même compte usurpé 8 fois |
| Accès des administrateurs aux postes non encadrés | P03 | Installation du keylogger sans alerte possible |
| Preuves insuffisantes pour une procédure | P10 (J1, J3) | Fuite non prouvable, usurpation établie par corrélation |

---

## 7. Cadre juridique d'une investigation réelle

Les données étant synthétiques, cette annexe a pu consulter le contenu des courriels. Dans une investigation réelle chez DATACORP, il faudrait respecter les règles suivantes :

- **Proportionnalité et transparence** (Code du travail L1121-1 et L1222-4, RGPD art. 5) : une investigation ciblée, déclenchée par un fait précis, et des collaborateurs informés au préalable de l'existence des dispositifs de contrôle par la charte informatique.
- **Correspondance privée** : les messages identifiés comme personnels ne peuvent pas être ouverts librement par l'employeur (Cass. soc., 2 octobre 2001, *Nikon*). Les données professionnelles sont présumées accessibles.
- **Valeur probante** : extraction par une personne habilitée, calcul d'empreintes, conservation d'une copie intègre et traçabilité (ISO 27001 5.28, ISO/IEC 27037). Le DPO, la RH et le service juridique sont associés dès le début.
- **Délai disciplinaire** : l'employeur dispose de deux mois à partir du jour où il a connaissance d'un fait fautif pour engager une procédure (L1332-4). Détecter vite compte aussi sur le plan juridique.

## 8. Limites

- **Données synthétiques et scénarios scriptés.** Certaines régularités viennent sans doute du générateur : 30 sur 30, 10 sur 10, un même manager visé huit fois. Elles sont présentées comme des faits constatés dans les journaux de DATACORP, pas comme des lois générales.
- **Revue rétrospective.** La clé de réponses a servi à choisir les cas et à identifier les actes. Un analyste réel partirait d'une alerte, sans savoir s'il s'agit d'un incident.
- **Un cas par scénario.** La section 6 vérifie que les constats valent pour tout le scénario, mais les chronologies détaillées restent individuelles.
- **Les pistes d'amélioration ne sont pas évaluées.** Elles ont été inspirées par les cas eux-mêmes ; les mesurer sur les mêmes données serait circulaire.
