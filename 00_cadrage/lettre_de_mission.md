# Lettre de mission — Audit du dispositif de prévention et de détection des Insider Threats

| | |
|---|---|
| **Client** | DATACORP |
| **Commanditaire** | Direction Générale / RSSI de DATACORP |
| **Auditeurs** | Khalil Aaraba et Walid Benhachimi |
| **Date** | 5 décembre 2026 |
| **Version** | 1.0 |
| **Classification** | Confidentiel — diffusion restreinte |

---

## 1. Contexte

DATACORP souhaite évaluer sa capacité à identifier un collaborateur présentant un comportement à risque ou une tentative d'exfiltration de données.

La menace interne (*insider threat*) désigne le risque qu'une personne disposant d'un accès légitime au système d'information (salarié, ancien salarié, prestataire) l'utilise, intentionnellement ou non, au détriment de l'organisation : vol de données, sabotage, fraude, usurpation d'identité.

Cette menace est difficile à traiter pour deux raisons :
- l'auteur utilise des **accès légitimes**, ce qui rend inopérants une grande partie des contrôles périmétriques ;
- les signaux sont **faibles et dispersés** entre plusieurs sources (connexions, périphériques, web, messagerie, RH).

Pour l'audit, DATACORP met à disposition les journaux d'activité de son système d'information. Ils correspondent au jeu de données *CERT Insider Threat Test Dataset* (Carnegie Mellon University, Software Engineering Institute), version **r4.2**.

## 2. Objectifs de l'audit

1. **Prévention** : évaluer l'existence et l'efficacité des mesures qui réduisent la probabilité d'un incident interne (gestion des accès et du cycle de vie RH, supports amovibles, filtrage web, messagerie, politique d'usage).
2. **Détection** : mesurer la capacité de DATACORP à repérer, à partir de ses journaux, un collaborateur à risque ou une exfiltration, et dans quel délai.
3. **Investigation** : vérifier que les journaux disponibles permettent de reconstituer un incident a posteriori (traçabilité, imputabilité, preuves).
4. **Recommandations** : proposer un plan de remédiation priorisé et réaliste.

## 3. Périmètre

### Inclus
- Les journaux d'activité fournis : connexions et déconnexions (`logon`), périphériques amovibles (`device`), fichiers (`file`), messagerie (`email`), navigation web (`http`).
- Le référentiel des utilisateurs (annuaire LDAP mensuel : rôle, service, responsable).
- Les données psychométriques fournies (profil OCEAN), utilisées comme **contexte uniquement**.
- Les mesures de prévention et de détection **observables à travers ces journaux**.

### Exclus
- Les tests d'intrusion et les tests techniques sur l'infrastructure réelle.
- Les contrôles d'accès physique, la sécurité réseau et périmétrique.
- L'audit organisationnel par entretiens (aucun interlocuteur DATACORP n'est disponible ; voir §6).
- La menace interne **non intentionnelle** (erreur, négligence), sauf quand elle apparaît incidemment.

## 4. Scénarios de menace retenus

Ces scénarios viennent des référentiels (CERT, MITRE ATT&CK) et non des données. Ils guident les tests d'audit.

| # | Scénario | Exemples de signaux attendus |
|---|---|---|
| S1 | **Exfiltration par support amovible** | Utilisation inhabituelle de clés USB, copie massive de fichiers |
| S2 | **Exfiltration par le web** (stockage cloud, sites de fuite) | Envois vers des services de partage, sites à risque |
| S3 | **Exfiltration par la messagerie** | Courriels vers l'extérieur avec pièces jointes, adresses personnelles |
| S4 | **Départ d'un collaborateur** | Recherche d'emploi, puis hausse de l'activité de copie avant le départ |
| S5 | **Abus de privilèges, sabotage, usurpation** | Administrateur hors horaires, connexion sur le poste d'un tiers, logiciel malveillant |
| S6 | **Accès après le départ** | Activité d'un compte après la date de sortie |

## 5. Démarche

| Phase | Contenu | Sprint |
|---|---|---|
| 1. Cadrage | Lettre de mission, référentiels, méthodologie | 0 |
| 2. Collecte et compréhension | Inventaire des journaux, qualité des données, couverture | 1 |
| 3. Tests de prévention | Vérification des contrôles préventifs à partir des journaux | 2 |
| 4. Tests de détection | Détection par règles, puis détection comportementale (UEBA), évaluées sur la vérité terrain | 3 – 4 |
| 5. Investigation | Reconstitution de cas | 5 |
| 6. Synthèse | Constats, cotation des risques, recommandations | 6 |
| 7. Restitution | Rapport, tableau de bord, soutenance | 7 |

La méthodologie détaillée (échelles de cotation, métriques, règles de preuve) figure dans `methodologie.md`.

## 6. Hypothèses et limites

- **Données synthétiques.** Les journaux sont générés artificiellement. Ils reproduisent des comportements réalistes, mais ne contiennent ni le bruit ni les cas limites d'un SI réel. Les performances de détection mesurées sont donc **indicatives**.
- **Pas d'entretiens.** En l'absence d'interlocuteurs, l'existence d'un contrôle est **déduite des journaux** (par exemple, si des clés USB sont utilisées par de nombreux utilisateurs, aucun blocage des supports amovibles n'est en place). Chaque déduction est signalée comme telle dans le rapport.
- **Vérité terrain.** Le jeu de données comprend une clé de réponses qui identifie les insiders malveillants. Elle sert **exclusivement à mesurer** les performances des détections, jamais à les concevoir ou à les calibrer.
- **Psychométrie.** Les scores de personnalité ne sont pas utilisés comme critère de détection autonome, pour des raisons éthiques et juridiques (voir §7).

## 7. Cadre juridique et éthique

La surveillance de l'activité des salariés est encadrée en France. L'audit évaluera aussi la conformité du dispositif de détection à ce cadre :
- **RGPD** : licéité (intérêt légitime, art. 6), minimisation et limitation de conservation (art. 5), information des personnes (art. 13), analyse d'impact (art. 35) pour une surveillance systématique.
- **Code du travail** : proportionnalité des restrictions (art. L1121-1) et information préalable des salariés sur tout dispositif de collecte (art. L1222-4). Le CSE doit être informé et consulté (art. L2312-38).
- **Recommandations de la CNIL** sur le contrôle de l'activité des salariés et la journalisation.

## 8. Livrables

| Livrable | Format |
|---|---|
| Lettre de mission, référentiels, méthodologie | Markdown |
| Dictionnaire de données et cartographie des sources | Markdown |
| Matrice d'évaluation des contrôles de prévention | Excel |
| Code de détection (règles, UEBA) et résultats d'évaluation | Python, CSV |
| Annexe d'investigation (chronologies de cas) | Markdown, figures |
| Constats et recommandations | Excel |
| **Rapport d'audit** | Word |
| Tableau de bord de détection | HTML |
| Support de soutenance | PowerPoint |

## 9. Confidentialité

Les données et les résultats de l'audit sont confidentiels. Les données brutes ne sont pas versionnées et restent stockées localement. Les identifiants d'utilisateurs cités dans le rapport sont ceux du jeu de données synthétique.

**Licence des données.** Le jeu de données est soumis au contrat de licence d'ExactData (fourni dans l'archive) :
- les données ne doivent pas être redistribuées, ni publiées en ligne (dépôt Git public compris) ;
- les livrables décrivent les **caractéristiques générales** des données et reproduisent le moins possible d'enregistrements bruts ;
- tout extrait brut cité dans un livrable est accompagné de la mention : *« Copyright © 2011 ExactData, LLC, All Rights Reserved. »*

---

**Pour DATACORP** — Nom, fonction, date, signature : ______________________

**Pour les auditeurs** — Khalil Aaraba et Walid Benhachimi, date, signatures : ______________________
