# Annexe — Dictionnaire des données et cartographie des sources

*Audit du dispositif de prévention et de détection des Insider Threats — DATACORP*
*Sprint 1 · version 1.0 · 5 décembre 2026*

> Données : CERT Insider Threat Test Dataset, release r4.2 (CMU SEI / ExactData).
> Copyright © 2011 ExactData, LLC, All Rights Reserved. Ce document décrit les caractéristiques générales des données et ne reproduit pas d'enregistrements bruts.
> Tous les chiffres proviennent de `outputs/tables/s1_*.csv` (script `src/profile_data.py`).

---

## 1. Vue d'ensemble

| Élément | Valeur |
|---|---|
| Période couverte | 2 janvier 2010 → 17 mai 2011 (environ 16,5 mois, 501 jours avec activité) |
| Utilisateurs | 1 000 (tous présents dans l'annuaire, les journaux et la psychométrie) |
| Postes de travail | 1 003 postes distincts dans les journaux de connexion |
| Volume total | 32,8 millions d'événements dans 5 journaux, plus l'annuaire et la psychométrie |
| Organisation | 1 business unit, 6 functional units, 22 départements, 42 rôles |
| Administrateurs système (rôle `ITAdmin`) | 40 utilisateurs, avec des privilèges d'accès globaux |
| Effectif | 1 000 au départ → 845 à la fin : **155 départs, aucune arrivée** |

**Intégrité de l'acquisition**
- L'archive téléchargée a la même empreinte SHA-256 que la liste officielle publiée par le CMU.
- Le nombre de lignes chargées en base est **identique** au nombre de lignes des fichiers bruts, pour chaque journal.
- Aucun identifiant d'événement n'est en double à l'intérieur d'un même journal.

## 2. Description des sources

### 2.1 `logon` — Connexions et déconnexions
| Champ | Description |
|---|---|
| id | Identifiant d'événement (unique dans ce fichier uniquement) |
| date | Horodatage (MM/JJ/AAAA HH:MM:SS) |
| user | Identifiant de l'utilisateur (ex. format `ABC1234`) |
| pc | Poste concerné |
| activity | `Logon` ou `Logoff` |

- **Volume :** 854 859 événements (470 591 Logon, 384 268 Logoff), 1 000 utilisateurs, 1 003 postes.
- Chaque utilisateur a un poste attitré. **320 utilisateurs** se connectent sur plus d'un poste (postes partagés ou poste d'un collègue).
- Les **déverrouillages d'écran sont enregistrés comme des connexions**, mais les verrouillages ne sont pas journalisés. Cela explique l'écart d'environ 86 000 entre Logon et Logoff.
- D'après la documentation, une petite part des connexions **n'est volontairement pas enregistrée**, pour simuler des données imparfaites.
- 12,8 % des événements tombent hors de la plage 7 h – 19 h et 2,4 % le week-end.

### 2.2 `device` — Supports amovibles (clés USB)
| Champ | Description |
|---|---|
| id, date, user, pc | Comme `logon` |
| activity | `Connect` ou `Disconnect` |

- **Volume :** 405 380 événements, **265 utilisateurs (26,5 %)**, 971 postes.
- Un branchement peut ne pas avoir de débranchement correspondant si le poste est éteint avant le retrait (203 339 Connect pour 202 041 Disconnect).
- **Le type et l'identifiant du périphérique ne sont pas journalisés** : on ne sait pas quelle clé a été utilisée, ni si elle appartient à l'entreprise.

### 2.3 `file` — Copies de fichiers vers un support amovible
| Champ | Description |
|---|---|
| id, date, user, pc | Comme `logon` |
| filename | Nom du fichier copié |
| content | En-tête hexadécimal du fichier, puis mots-clés du contenu |

- **Volume :** 445 581 copies, 264 utilisateurs, 956 postes.
- **Chaque ligne correspond à une copie vers un support amovible.** Ce journal est donc en pratique un journal d'exfiltration potentielle par USB.
- Ni le chemin source, ni la taille, ni la classification du fichier ne sont journalisés.

### 2.4 `email` — Messagerie
| Champ | Description |
|---|---|
| id, date, user, pc | Comme `logon` |
| to, cc, bcc | Destinataires (séparés par `;`) |
| from | Adresse de l'expéditeur |
| size | Taille du message en octets, sans les pièces jointes |
| attachments | Nombre de pièces jointes |
| content | Mots-clés du contenu (sans distinction objet / corps) |

- **Volume :** 2 629 979 messages, 1 000 utilisateurs.
- **37,6 %** des messages sont envoyés depuis une **adresse non professionnelle**, et **les 1 000 utilisateurs** l'ont fait au moins une fois.
- **48,1 %** des messages ont au moins un destinataire externe, et **11,2 %** partent vers l'extérieur avec une pièce jointe.
- Les principaux domaines externes sont des messageries grand public (gmail.com, yahoo.com, hotmail.com, aol.com…).
- Le nom, le type et la taille des pièces jointes ne sont pas journalisés (seulement leur nombre).
- CC est vide dans 61 % des messages et BCC dans 84 % : c'est normal, ces champs sont facultatifs.

### 2.5 `http` — Navigation web
| Champ | Description |
|---|---|
| id, date, user, pc | Comme `logon` |
| url | URL complète visitée |
| content | Mots-clés du contenu de la page |

- **Volume :** 28 434 423 requêtes, 1 000 utilisateurs, **475 domaines distincts**.
- **Aucune distinction entre consultation, téléchargement et envoi (upload).** Une exfiltration par le web ne peut être déduite que de la destination (stockage cloud, site de fuite), pas de l'action.
- Aucun événement de blocage (proxy, filtrage) n'apparaît.

### 2.6 `ldap` — Annuaire (instantané mensuel)
| Champ | Description |
|---|---|
| employee_name, user_id, email | Identité |
| role | Fonction (42 valeurs, dont `ITAdmin`) |
| business_unit, functional_unit, department, team | Rattachement organisationnel |
| supervisor | Nom du responsable hiérarchique |
| month *(ajouté)* | Mois de l'instantané (2009-12 → 2011-05, 18 fichiers) |

- Un utilisateur qui disparaît de l'annuaire est considéré comme **parti**. Il n'existe pas de date de départ exacte : seulement le mois.
- `team` est vide dans 13 % des lignes et `department` dans 1,5 % (des rôles rattachés directement à un niveau supérieur).

### 2.7 `psychometric` — Profil de personnalité (Big Five / OCEAN)
| Champ | Description |
|---|---|
| employee_name, user_id | Identité |
| O, C, E, A, N | Ouverture, Conscienciosité, Extraversion, Agréabilité, Névrosisme (scores de 10 à 50) |

- Ces données **n'existeraient pas dans une entreprise réelle** : la documentation le précise elle-même. Elles ne sont utilisées qu'en contexte, jamais comme critère de détection (voir lettre de mission, §6 – 7).

## 3. Qualité des données

| Contrôle | Résultat | Conséquence pour l'audit |
|---|---|---|
| Lignes chargées = lignes brutes | ✅ pour les 5 journaux | Aucune perte au chargement |
| Doublons d'identifiants | ✅ aucun | — |
| Unicité des identifiants entre fichiers | ⚠️ non garantie (documentation) | Les jointures se font sur le couple (type, id) |
| Connexions manquantes | ⚠️ volontaires (documentation) | Les sessions reconstituées sont approximatives |
| Logoff manquants | ⚠️ environ 86 000 d'écart | La durée de session est imprécise ; on utilise plutôt la première et la dernière activité du jour |
| Disconnect USB manquants | ⚠️ environ 1 300 | Durée de branchement imprécise ; on compte les branchements |
| Champs vides | Uniquement des champs facultatifs (cc, bcc, team…) | Aucun impact |
| Cohérence des utilisateurs entre sources | ✅ 1 000 utilisateurs partout | Corrélation multi-sources possible |

## 4. Cartographie : source → contrôle → question d'audit

| Source | Contrôle(s) évalué(s) | Question d'audit | Référentiel |
|---|---|---|---|
| `ldap` + `logon` | Désactivation des comptes au départ | Des comptes sont-ils encore utilisés après le départ ? | ISO 6.5, NIST PS-4, AC-2, CERT-13 |
| `ldap` + `logon` | Revue des droits, moindre privilège | Les utilisateurs se connectent-ils sur des postes qui ne sont pas les leurs ? | ISO 5.15, 5.18, NIST AC-6, CERT-11 |
| `ldap` (`ITAdmin`) + toutes sources | Surveillance des comptes à privilèges | L'activité des administrateurs fait-elle l'objet d'un suivi renforcé ? | ISO 8.2, CERT-8 |
| `logon` | Encadrement des horaires | L'activité hors heures ouvrées est-elle limitée et surveillée ? | NIST AC-2(12), CERT-10 |
| `device` + `file` | Contrôle des supports amovibles | Qui peut utiliser une clé USB ? L'usage est-il limité aux besoins métier ? | ISO 7.10, 8.12, NIST MP-7, CERT-12 |
| `file` | Prévention de la fuite de données | Les copies massives ou inhabituelles sont-elles repérées ? | ISO 8.12, NIST SC-7(10) |
| `email` | Transfert de l'information, DLP messagerie | Les envois externes avec pièces jointes et l'usage d'adresses personnelles sont-ils encadrés ? | ISO 5.14, 8.12, CERT-12 |
| `http` | Filtrage web | L'accès aux stockages cloud, aux sites de fuite et aux sites de recherche d'emploi est-il filtré ou surveillé ? | ISO 8.23, MITRE T1567 |
| toutes | Journalisation | Les journaux suffisent-ils pour détecter et pour enquêter ? | ISO 8.15, 5.28, NIST AU-12 |
| toutes | Surveillance et corrélation | Les sources sont-elles corrélées pour repérer un changement de comportement ? | ISO 8.16, NIST SI-4, PM-12, CERT-9, CERT-10 |
| `ldap` + toutes | Détection des collaborateurs sur le départ | L'activité des collaborateurs partants est-elle suivie de près ? | CERT-4, CERT-13, NIST AC-2(13) |

## 5. Lacunes de journalisation observées

Ces lacunes seront reprises comme constats au Sprint 6 (critère : ISO 27001 8.15 Journalisation).

| # | Lacune | Impact sur la détection et l'enquête |
|---|---|---|
| J1 | Le web ne distingue pas consultation et envoi | Impossible de prouver un upload, ni d'en connaître le volume |
| J2 | Le journal de fichiers ne couvre que les copies vers USB, sans chemin source ni taille | Aucune visibilité sur l'accès aux données sensibles en amont |
| J3 | Le périphérique USB n'est pas identifié | Impossible de distinguer une clé d'entreprise d'une clé personnelle |
| J4 | Les verrouillages d'écran ne sont pas journalisés et certaines connexions manquent | Sessions et présence au poste imprécises |
| J5 | Les pièces jointes ne sont pas décrites (nom, type, taille) | Pas de DLP possible sur la messagerie |
| J6 | Aucun événement de blocage ou d'alerte (proxy, DLP, antivirus) | Rien ne montre que des contrôles de prévention actifs existent |
| J7 | Aucun journal d'impression, d'accès distant, de commandes à privilèges ou d'accès physique | Des canaux d'exfiltration et d'abus restent invisibles |
| J8 | Les événements RH se limitent à la disparition de l'annuaire (date approximative au mois) | Aucun signal précoce : démission annoncée, préavis, conflit, évaluation |

## 6. Vérité terrain (clé de réponses)

| Scénario | Insiders | Événements malveillants | Retrouvés dans les journaux |
|---|---|---|---|
| 1 | 30 | 345 | 345 (100 %) |
| 2 | 30 | 6 765 | 6 765 (100 %) |
| 3 | 10 | 213 | 213 (100 %) |
| **Total** | **70** (7 % des utilisateurs) | **7 323** | **100 %** |

- La vérité terrain est stockée dans des tables à part (`gt_insiders`, `gt_events`). Elle sert **uniquement à évaluer** les détections (voir méthodologie, §3).
- La documentation qualifie ce jeu de *« dense needles »* : la proportion d'insiders y est **volontairement irréaliste**. Les précisions mesurées seront donc plus élevées que dans une entreprise réelle, où la menace est bien plus rare. Le rapport le signalera.

## 7. Implications pour la suite

- **Sprint 2 (prévention) :** l'usage de l'USB dans toutes les fonctions (26,5 % des utilisateurs, 42,5 % des administrateurs), les envois externes massifs et l'usage d'adresses personnelles laissent penser que les contrôles préventifs sur les canaux d'exfiltration sont absents ou permissifs. C'est à tester.
- **Sprints 3 – 4 (détection) :** les journaux permettent une corrélation multi-sources sur les 1 000 utilisateurs. La documentation des données confirme que les écarts au comportement habituel de chaque utilisateur sont les indicateurs pertinents (horaires, USB, copies de fichiers, navigation, destinataires des courriels). Cela rejoint la pratique CERT-10.
- **Hypothèse retenue pour les heures ouvrées :** 7 h – 19 h. Elle est cohérente avec le profil horaire observé (`outputs/figures/s1_profil_horaire.png`).
