# WikiRepère

WikiRepère analyse l’activité éditoriale et les références d’articles de Wikipédia. Le premier référentiel compare des articles de Wikipédia en français.

## Comment ça marche ?

1. Saisissez un titre ou une URL Wikipédia et choisissez une période d’observation en UTC.
2. Consultez la chronologie des consultations, des modifications, des annulations et des protections publiques.
3. Examinez les références de l’article, les agrégats de blocages locaux et les thèmes proposés par le modèle de Wikimédia.
4. Comparez les indicateurs à un corpus sur la même période et exportez les résultats en CSV ou JSON.

Le référentiel pilote comprend cinq thèmes de 100 articles chacun. La fiche affiche les effectifs valides et distingue les zéros observés, les collectes partielles et les valeurs indisponibles.

## Origine et principales évolutions

WikiRepère est une reprise indépendante de [Wikimétron 2.0](https://github.com/opinionscience/wikimetron2.0), à partir du commit [5453f8f](https://github.com/opinionscience/wikimetron2.0/commit/5453f8f). Le dépôt conserve l’historique et la [notice de droits d’origine](license.md). Le code est sous [GNU AGPL v3 ou ultérieure](LICENSE).

| Évolution | WikiRepère |
| --- | --- |
| Références | Les notes avec URL sont confrontées à une révision précise de la seule section `enRspBlacklisted` de Cite Unseen. |
| Activité éditoriale | Les indicateurs partagent un historique de révisions et publient leur couverture. Les annulations observées figurent dans la chronologie. |
| Blocages | Des agrégats de données publiques remplacent l’ancienne liste statique de faux-nez. |
| Lecture des résultats | Les scores de risque agrégés ont été retirés. Les mesures sont présentées avec leur définition, leur dénominateur et un référentiel thématique lorsque les données le permettent. |
| Réutilisation | Le corpus et les résultats sont téléchargeables. Les sources et les révisions analysées sont indiquées. |

Le [rapport d’audit](AUDIT.md) détaille les changements. La [méthode](METHODE.md) documente les critères d’échantillonnage, les sources et les limites.

## Exécution

[Installation, tests et déploiement](EXECUTION.md) · [Dépôt GitLab pour Toolforge](https://gitlab.wikimedia.org/toolforge-repos/wikirepere)

Le déploiement utilise un service Web et un worker sur Toolforge. Les collectes de WikiRepère s’appuient sur MediaWiki, Pageviews, la classification thématique de Wikimédia et Cite Unseen. Toolforge permet aussi de tester les API de Wikimédia Enterprise sans jeton. L’accès a été validé sur quatre articles, en comparant les références à celles des mêmes révisions dans MediaWiki. Enterprise reste une source d’évaluation pour cette version. [Protocole Enterprise](TOOLFORGE-ENTERPRISE.md)
