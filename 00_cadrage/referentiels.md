# Référentiels d'audit

Chaque constat de l'audit sera rattaché à au moins un critère de ce document. Les correspondances avec les journaux de DATACORP seront complétées au Sprint 1.

---

## 1. CERT — *Common Sense Guide to Mitigating Insider Threats* (7ᵉ édition, 2022)

C'est le référentiel principal, spécialisé sur la menace interne et publié par l'équipe qui a créé le jeu de données. Pratiques retenues pour l'audit :

| Code | Pratique (résumé) | Domaine |
|---|---|---|
| CERT-1 | Connaître et protéger ses actifs critiques | Gouvernance |
| CERT-2 | Mettre en place un programme formel de gestion de la menace interne | Gouvernance |
| CERT-3 | Documenter et appliquer de façon cohérente les politiques et contrôles | Gouvernance |
| CERT-4 | Surveiller les comportements suspects dès le recrutement et y répondre | RH |
| CERT-5 | Intégrer la menace interne à l'analyse de risques de l'entreprise | Gouvernance |
| CERT-6 | Sensibiliser régulièrement tous les collaborateurs à la menace interne | Sensibilisation |
| CERT-7 | Appliquer des politiques strictes de gestion des comptes et des mots de passe | Accès |
| CERT-8 | Contrôler et surveiller de près les utilisateurs à privilèges | Accès |
| CERT-9 | Surveiller les actions des collaborateurs en corrélant plusieurs sources | Détection |
| CERT-10 | Établir une référence de comportement normal (réseau et collaborateurs) | Détection |
| CERT-11 | Appliquer la séparation des tâches et le moindre privilège | Accès |
| CERT-12 | Fermer les canaux d'exfiltration non autorisés | Prévention |
| CERT-13 | Formaliser une procédure complète de départ des collaborateurs | RH |

> La numérotation CERT-n est interne à cet audit. Elle ne reprend pas celle du guide.

## 2. ISO/IEC 27001:2022 — Annexe A

| Mesure | Intitulé | Lien avec la menace interne |
|---|---|---|
| 5.3 | Séparation des tâches | Limiter les possibilités d'abus par une seule personne |
| 5.10 | Utilisation correcte de l'information et des actifs | Charte informatique, usages autorisés |
| 5.14 | Transfert de l'information | Messagerie, envois externes |
| 5.15 | Contrôle d'accès | Règles d'accès aux postes et aux données |
| 5.18 | Droits d'accès | Attribution, revue et retrait des droits |
| 5.24 – 5.26 | Gestion des incidents | Préparation, qualification, réponse |
| 5.28 | Collecte de preuves | Capacité d'investigation |
| 6.1 | Sélection des candidats | Vérifications à l'embauche |
| 6.3 | Sensibilisation, apprentissage et formation | Sensibilisation à la menace interne |
| 6.4 | Processus disciplinaire | Effet dissuasif |
| 6.5 | Responsabilités après la fin ou le changement d'un emploi | Désactivation des comptes au départ |
| 7.10 | Supports de stockage | Supports amovibles |
| 8.2 | Droits d'accès privilégiés | Administrateurs |
| 8.12 | Prévention de la fuite de données | DLP |
| 8.15 | Journalisation | Disponibilité et qualité des journaux |
| 8.16 | Activités de surveillance | Détection des comportements anormaux |
| 8.23 | Filtrage web | Sites à risque, stockage cloud |

## 3. NIST SP 800-53 Rev. 5

| Contrôle | Intitulé |
|---|---|
| PM-12 | Insider Threat Program |
| AC-2 | Account Management, notamment (12) *Account Monitoring for Atypical Usage* et (13) *Disable Accounts for High-Risk Individuals* |
| AC-6 | Least Privilege |
| AT-2(2) | Literacy Training and Awareness — Insider Threat |
| AU-6 | Audit Record Review, Analysis, and Reporting |
| AU-12 | Audit Record Generation |
| IR-4(6) | Incident Handling — Insider Threats |
| MP-7 | Media Use |
| PS-4 | Personnel Termination |
| PS-5 | Personnel Transfer |
| SC-7(10) | Boundary Protection — Prevent Exfiltration |
| SI-4 | System Monitoring |

## 4. MITRE ATT&CK (Enterprise)

Ce référentiel sert à décrire les techniques d'attaque et à justifier les règles de détection.

| Technique | Nom | Scénario |
|---|---|---|
| T1078 | Valid Accounts | S5, S6 |
| T1005 | Data from Local System | S1 – S3 |
| T1056.001 | Input Capture: Keylogging | S5 |
| T1052.001 | Exfiltration over Physical Medium: USB | S1, S4 |
| T1567 / T1567.002 | Exfiltration Over Web Service / to Cloud Storage | S2 |
| T1048 | Exfiltration Over Alternative Protocol | S2, S3 |
| T1114 | Email Collection | S3 |

## 5. Cadre juridique (France / UE)

| Texte | Exigence |
|---|---|
| RGPD art. 5 | Minimisation, limitation de la conservation |
| RGPD art. 6 | Base légale (intérêt légitime de l'employeur) |
| RGPD art. 13 | Information des personnes concernées |
| RGPD art. 35 | Analyse d'impact (AIPD) en cas de surveillance systématique |
| Code du travail L1121-1 | Restrictions proportionnées au but recherché |
| Code du travail L1222-4 | Information préalable du salarié sur tout dispositif de collecte |
| Code du travail L2312-38 | Information et consultation du CSE |
| CNIL | Recommandations sur la surveillance des salariés et la journalisation |
