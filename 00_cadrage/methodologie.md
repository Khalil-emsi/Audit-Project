# Méthodologie d'audit

## 1. Chaîne de preuve

Chaque constat suit le même schéma :

> **Constat** (ce qui est observé) → **Critère** (l'exigence du référentiel) → **Preuve** (requête ou analyse reproductible et son résultat) → **Cause probable** → **Impact / risque** → **Recommandation**

Règles de preuve :
- Chaque preuve est **reproductible** : le code qui la produit se trouve dans `src/` ou `notebooks/`, et ses résultats dans `outputs/`.
- On distingue toujours une **preuve directe** (observée dans les journaux) d'une **déduction** (par exemple, l'absence de blocage USB déduite d'un usage généralisé).
- Les chiffres cités dans le rapport proviennent des fichiers de `outputs/tables/`.

## 2. Évaluation des contrôles de prévention

### Statut
| Statut | Définition |
|---|---|
| **Existant** | Le contrôle est en place et efficace dans les journaux |
| **Partiel** | Le contrôle existe, mais avec des exceptions ou des contournements observés |
| **Absent** | Aucun élément ne montre que le contrôle existe, ou les journaux le contredisent |
| **Non évaluable** | Les journaux ne permettent pas de conclure |

### Maturité (échelle de 0 à 5, inspirée de CMMI)
| Niveau | Description |
|---|---|
| 0 | Inexistant |
| 1 | Initial : pratiques ponctuelles, non formalisées |
| 2 | Reproductible : pratique répétée mais non documentée |
| 3 | Défini : processus documenté et appliqué |
| 4 | Maîtrisé : processus mesuré et contrôlé |
| 5 | Optimisé : amélioration continue |

## 3. Évaluation de la détection

On utilise la clé de réponses du jeu de données comme vérité terrain, **uniquement pour l'évaluation**.

| Métrique | Définition | Pourquoi elle compte |
|---|---|---|
| **Rappel (utilisateur)** | Part des insiders malveillants signalés au moins une fois | Capacité à identifier le collaborateur à risque |
| **Précision (utilisateur)** | Part des utilisateurs signalés qui sont réellement malveillants | Charge inutile pour les analystes |
| **Rappel (jour)** | Part des jours d'activité malveillante signalés | Capacité à repérer l'acte lui-même |
| **Alertes par jour** | Nombre moyen d'alertes produites chaque jour | Faisabilité opérationnelle pour un SOC |
| **Délai de détection** | Temps entre le premier acte malveillant et la première alerte | Possibilité d'agir avant l'exfiltration |
| **Précision@K** | Part d'insiders dans les K utilisateurs les mieux classés | Pertinence de la liste remise à l'analyste |

Pour éviter de calibrer les détections sur la vérité terrain :
- les seuils sont fixés à partir de la **distribution des données** (percentiles, écarts à la référence de l'utilisateur), avant toute comparaison avec la clé de réponses ;
- si un ajustement est fait après l'évaluation, il est documenté et justifié.

**Investigations (Sprint 5).** Pour la revue post-incident, la clé de réponses joue le rôle du dossier d'incident : elle sert à choisir les cas, selon des critères fixés à l'avance, et à marquer les actes avérés. La reconstruction repose sur les journaux. Les enseignements tirés des cas ne sont pas réinjectés dans les détections.

## 4. Cotation des risques

**Risque = Probabilité × Impact**, chacun noté de 1 à 4.

| Note | Probabilité | Impact |
|---|---|---|
| 1 | Rare | Faible : gêne limitée |
| 2 | Possible | Modéré : perte de données non sensibles, impact interne |
| 3 | Probable | Important : fuite de données sensibles, impact financier ou image |
| 4 | Quasi certain | Critique : fuite massive, sanction réglementaire, arrêt d'activité |

| Score | Niveau | Priorité de la recommandation |
|---|---|---|
| 1 – 3 | Faible | Amélioration continue |
| 4 – 6 | Moyen | Moyen terme (6 – 12 mois) |
| 8 – 9 | Élevé | Court terme (< 6 mois) |
| 12 – 16 | Critique | Immédiat (quick win ou mesure d'urgence) |

## 5. Outils

- **Python 3.14** : pandas, DuckDB (requêtes SQL sur les gros fichiers), scikit-learn (détection d'anomalies), matplotlib et seaborn (graphiques).
- **Git** pour versionner le code et les documents (les données brutes ne sont pas versionnées).
- **Word, Excel, PowerPoint** pour les livrables finaux, générés en partie depuis Python.
