# Audit initial de Wikimetron 2.0

## Périmètre

WikiRepère est le nom de travail. Cette note porte sur la révision Git `5453f8f` du [dépôt original](https://github.com/opinionscience/wikimetron2.0). Le clone local conserve l’historique et les crédits. Le fichier `license.md` indique GNU AGPL v3 ou ultérieure.

## Références et Cite Unseen

- Le pipeline appelle `get_blacklist_share` avec le fichier `backend/wikimetron/metrics/blacklist.csv`. Le parcours testé ne charge pas Cite Unseen en temps réel. Le CSV fournit 2 642 valeurs de domaine distinctes après normalisation par le chargeur original. La provenance de ces valeurs reste à établir.
- Test local avec le code original et du wikitexte fictif. Un lien vers un domaine de la liste, placé uniquement dans « Liens externes », produit une valeur de 1,0. La recherche d’URL couvre tout le wikitexte. Cette valeur est un indicateur binaire de présence et ne mesure aucune proportion de références.
- Test sur l’API de Meta-Wiki. Pour la [révision 31355099](https://meta.wikimedia.org/w/index.php?oldid=31355099#enRspBlacklisted), `action=parse` avec `prop=tocdata|revid` résout l’index de l’ancre `enRspBlacklisted`. Un second appel avec `oldid=31355099`, cet index et `prop=wikitext|revid` renvoie le wikitexte de la section 2 seule. L’index doit être résolu à chaque révision. [Documentation MediaWiki](https://www.mediawiki.org/wiki/API:Parsing_wikitext)
- Une comparaison ciblée des valeurs simples du paramètre `url` a retrouvé `kommersant.ru` et `thenation.com` dans le CSV et dans la section `enRspGenerallyReliable` de la révision testée. Ces deux valeurs sont absentes des entrées simples examinées de `enRspBlacklisted`. Ce contrôle ne reconstitue ni la provenance du CSV ni la portée de l’ensemble des règles Cite Unseen.

## Architecture et points à contrôler

- FastAPI expose les analyses. Le code de l’API enregistre leur état en mémoire et lance le travail en arrière-plan dans le service Web. La configuration Docker Compose démarre aussi PostgreSQL et Redis. Avant une adaptation pour Toolforge, vérifier quels parcours emploient réellement ces services et déplacer les traitements longs vers un processus de travail avec stockage durable.
- React affiche les résultats. Le pipeline d’origine fournit des scores pondérés, dont un indicateur nommé « Suspicious sources » et un indicateur « Sockpuppets » alimenté par `faux_nez.csv`.
- Les modules utilisent entre autres l’API MediaWiki, les statistiques de consultation et des services de prédiction. Il reste à vérifier les appels, les formules et l’affichage de bout en bout pour chaque indicateur conservé.

## Validation locale

Les dépendances Python déclarées ont été installées dans un environnement virtuel. L'application FastAPI amont a répondu HTTP 200 sur `/health` et `/openapi.json` via un client ASGI local. Le parcours de collecte complet et l’interface restent à valider.

## Inventaire des 17 modules actifs sur la révision amont

| Mesure d’origine | Observation | Décision proposée pour la recette |
| --- | --- | --- |
| Pic de consultations | Série Pageviews et score relatif au trafic habituel | Conserver la série et son dénominateur, recalibrer le pic sur les jours couverts et le corpus |
| Pic de modifications | Historique des révisions et score de pic | Conserver le volume et la série, recalibrer le pic et signaler les collectes incomplètes |
| Protection | Interroge l’état courant | Conserver le niveau et la date du relevé. Traiter les protections historiques séparément |
| Références nécessaires | Compte des modèles de maintenance selon la langue | Renommer « mentions de référence nécessaire » et conserver le nombre observé à une révision fixée |
| Ajouts et retraits | Estime le solde de taille entre révisions | Afficher des variations en octets si utiles. Ce signal ne mesure pas combien d’informations ont été ajoutées |
| Dernière modification | Transforme l’ancienneté en score plafonné | Afficher la date directement |
| Article labellisé | Analyse la page de discussion et convertit le label en score | Afficher le label communautaire et la version de Wikipédia |
| Bilan des contributeurs | Explore aussi l’activité des éditeurs hors de l’article | Écarter du tableau par défaut. La métrique déborde de l’article et de la fenêtre étudiée |
| Concentration des contributions | S’appuie sur un nombre limité de révisions et une pondération | Recalculer sur les révisions observées pendant la fenêtre. Afficher la part et le volume |
| Activité sporadique | Échantillonne des comptes et leurs contributions | Écarter du tableau par défaut. Le résultat dépend de l’échantillon et de l’activité hors de l’article |
| Concentration des sources | Calcule une concentration par domaine à partir du wikitexte | Réutiliser les références rendues pour afficher une distribution documentée |
| Discussion | Convertit la taille ou le nombre de discussions via des seuils | Si conservé, afficher le volume et sa fenêtre. Une discussion longue peut remplir plusieurs fonctions |
| Anonymat | Heuristique sur les auteurs | Écarter l’intitulé. Une mesure future devra distinguer comptes enregistrés et temporaires via des métadonnées publiques |
| Sources suspectes | CSV local et présence binaire d’un domaine | Remplacé par le bloc Cite Unseen, en dehors du score |
| Risque de révocation | Appelle Lift Wing pour prédire | Sortir du tableau par défaut. Mesurer les révisions annulées avec balises documentées et contrôles sur des révisions réelles |
| « Sockpuppets » | CSV statique et balayage de l’historique des auteurs | Remplacer par des agrégats de blocages publics. La recette ne doit pas exposer de noms |
| Bonus contributeurs privilégiés | Pondération fondée sur le statut des contributeurs | Écarter du tableau par défaut. Cette pondération n’a pas de validation fournie |

Les modules `minor_edits.py`, `quality_metrics.py`, `readability.py` et `ref_risk.py` sont présents mais ne font pas partie des 17 appels du pipeline étudié. Cela ne démontre ni leur obsolescence technique ni la disponibilité de leurs modèles. Aucun retrait d’endpoint n’a été établi uniquement à partir d’un échec ou d’un quota.

Le parcours API amont a été rejoué pour « Marie Curie » sur sept jours. La tâche est passée à `completed`, alors qu’un appel paginé de l’ancien module de faux-nez a reçu HTTP 429. Le code regroupe les erreurs de niveau métrique et les valeurs manquantes sous un 0 dans plusieurs parcours. La correction Cite Unseen contourne ce mécanisme par un résultat descriptif assorti d’un état explicite. Pour le reste, les contrats d’état et de couverture sont une condition de validation. Les 17 tâches parallèles déclenchées pour une page, leurs requêtes parfois redondantes et le stockage en mémoire doivent aussi être corrigés avant une mise en service publique.

## Test de la correction sur Wikipédia en français

Liste de Meta-Wiki à la [révision 31355099](https://meta.wikimedia.org/w/index.php?oldid=31355099#enRspBlacklisted). Les 45 règles de cette révision sont de simples paramètres `url`. Le nouveau dénominateur est le nombre de notes rendues comportant au moins un lien web exploitable. Une note nommée réutilisée est comptée une fois. Les listes de liens externes et les bibliographies hors notes restent hors de ce périmètre.

| Article | Révision | Notes avec URL | Notes correspondantes |
| --- | ---: | ---: | ---: |
| Marie Curie | 241927721 | 60 | 0 |
| Breitbart News | 234509726 | 39 | 0 |
| Change.org | 241871181 | 28 | 1 |
| Crise climatique | 241147632 | 308 | 0 |

« Change.org » cite une publication du domaine `static.change.org`. Cette correspondance illustre la règle de sous-domaine et le caractère descriptif de l’indicateur. Les paramètres de date, d’auteur et d’éditeur de Cite Unseen restent à prendre en charge si la section en introduit. Un instantané qui contient une règle non interprétable est refusé et le dernier instantané exhaustif est conservé. Sans instantané valide, l’indicateur affiche une indisponibilité.

## Priorités suivantes pour la V1

1. Un historique de révisions partagé alimente volumes, concentration, annulations observées et chronologie. Il évite que plusieurs modules relisent la même période et permet de publier le nombre de révisions analysables.
2. Des annotations de chronologie documentent les changements de protection et les pics de vues, d’éditions ou d’annulations avec leur source.
3. Une comparaison conditionnée par le thème, la taille et la couverture affiche médiane et distribution. En l’absence d’observations comparables, le percentile est indisponible.
4. La fiche de résultats garde une lecture simple et ouvre les éléments de traçabilité à la demande. Les exports reprennent les versions exactes des sources et les définitions de calcul. Voir [la méthode et les travaux scientifiques](METHODE.md).

## Deuxième passe locale

Le moteur actif ne lance plus les métriques pondérées de Wikimetron. Il réutilise un seul historique paginé pour les modifications, les auteurs et les balises d’annulation. Le transport des lectures actives gère `Retry-After` et les erreurs `maxlag`. Les mesures complémentaires ont leurs propres états et dénominateurs. Les anciens modules restent consultables comme référence historique dans le dépôt et ne sont pas appelés par la fiche.

Les vérifications couvrent la collecte partielle après un 429, un zéro mesuré, une donnée indisponible, la reprise après un point d’enregistrement, les références, les dates et les comparaisons par taille. Le parcours local de « Change.org » a été rejoué dans Chromium et les deux fichiers exportés ont été vérifiés. Les accès Enterprise et le worker avec volume partagé restent à valider sur Toolforge.
