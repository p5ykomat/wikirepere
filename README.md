# WikiRepère

WikiRepère analyse l’activité éditoriale et les références d’articles de Wikipédia. Le premier référentiel compare des articles de Wikipédia en français.

Le parcours « Découvrir des passages » part des modifications publiques marquées comme annulées, sans liste d’articles préalable. Le suivi ponctuel recherche aussi des réapparitions d’un extrait et des ajouts ou retraits d’une adresse Web, puis compare une journée aux mêmes jours des trois semaines précédentes.

La veille en direct affiche les modifications et créations publiques sur Wikipédia en français, hors robots signalés. Elle échantillonne les diffs pour construire une carte des signaux par tranches de cinq minutes. Une lecture avec Qwen est proposée sur les diffs où plusieurs critères se rencontrent.

## Comment ça marche ?

1. Saisissez un titre ou une URL Wikipédia et choisissez une période d’observation en UTC.
2. Ouvrez la carte d’attention pour voir les sources discutées, les règles de blocage, les demandes de références et les ajouts annulés par section.
3. Examinez les diffs publics, les fils de discussion et les agrégats de blocages locaux. Analysez plusieurs articles ensemble pour repérer les adresses récurrentes.
4. Comparez les indicateurs à un corpus sur la même période et exportez les résultats en CSV ou JSON.

Le référentiel pilote comprend cinq thèmes de 100 articles chacun. La fiche affiche les effectifs valides et distingue les zéros observés, les collectes partielles et les valeurs indisponibles.

## Analyses complémentaires

L’option « Analyses complémentaires » ajoute les passages récurrents, les comparaisons proposées par MiniLM et Lift Wing, les synthèses de diffs de discussion et les champs Enterprise quand la révision correspond. Chaque résultat renvoie aux preuves et conserve sa couverture. MiniLM tourne dans un job Toolforge dédié avec les paquets CPU Debian contrôlés par empreinte. Les appels à Qwen sont servis par Lift Wing. [Audit des modèles et licences](AUDIT-MODELES.md)

## Origine et principales évolutions

WikiRepère est une reprise indépendante de [Wikimétron 2.0](https://github.com/opinionscience/wikimetron2.0), à partir du commit [5453f8f](https://github.com/opinionscience/wikimetron2.0/commit/5453f8f). Le dépôt conserve l’historique et la [notice de droits d’origine](license.md). Le code est sous [GNU AGPL v3 ou ultérieure](LICENSE).

| Évolution | WikiRepère |
| --- | --- |
| Références | Les notes avec URL sont confrontées à une révision précise de `enRspBlacklisted` de Cite Unseen. La carte ajoute l’Observatoire des sources francophone et les listes de domaines locaux et Wikimédia. |
| Activité éditoriale | Les indicateurs partagent un historique de révisions et publient leur couverture. Les annulations observées figurent dans la chronologie et les ajouts examinés dans la carte. |
| Blocages | Des agrégats de données publiques remplacent l’ancienne liste statique de faux-nez. |
| Lecture des résultats | Les scores de risque agrégés ont été retirés. Les mesures sont présentées avec leur définition, leur dénominateur et un référentiel thématique lorsque les données le permettent. |
| Réutilisation | Le corpus et les résultats sont téléchargeables. Les sources et les révisions analysées sont indiquées. |

Le [rapport d’audit](AUDIT.md) détaille les changements. La [méthode](METHODE.md) documente les critères d’échantillonnage, les sources et les limites.

## Exécution

[Installation, tests et déploiement](EXECUTION.md) · [Dépôt GitLab pour Toolforge](https://gitlab.wikimedia.org/toolforge-repos/wikirepere)

Le déploiement utilise un service Web et un worker sur Toolforge. Les collectes de WikiRepère s’appuient sur MediaWiki, Pageviews, la classification thématique de Wikimédia et Cite Unseen. Toolforge permet aussi de tester les API de Wikimédia Enterprise sans jeton. L’accès a été validé sur quatre articles, en comparant les références à celles des mêmes révisions dans MediaWiki. Le rapport utilise Enterprise uniquement quand le numéro de révision correspond au relevé MediaWiki. [Protocole Enterprise](TOOLFORGE-ENTERPRISE.md)
