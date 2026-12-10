# Données et méthode de WikiRepère

## Wikimedia Enterprise sur Toolforge

La [documentation d’accès communautaire](https://meta.wikimedia.org/wiki/Wikimedia_Enterprise/Access) confirme l’accès aux API Enterprise sans en-tête d’authentification depuis Toolforge, PAWS et Wikimedia Cloud VPS. Cet accès reste à tester depuis le futur service Toolforge.

Comparer [Structured Contents](https://enterprise.wikimedia.com/api/structured-contents/) en bêta au HTML MediaWiki sur les mêmes révisions. Le test doit couvrir les références nommées réutilisées, les URLs multiples, les liens d’archive, les modèles bibliographiques et les liens hors références. Employer la révision comme clé de comparaison. Si la révision demandée est absente dans Enterprise ou si l’extraction diverge, revenir à MediaWiki et l’indiquer. Exclure du dénominateur de couverture les documents non récupérés et publier leur nombre à part.

Les [signaux de crédibilité d’Enterprise](https://enterprise.wikimedia.com/docs/credibility-signals/) sont des modèles servis par Lift Wing. Évaluer leur pertinence séparément. Le risque de révocation prédit ne remplace jamais le taux de révocation observé et aucune prédiction ne participe à un score global par défaut.

## Réemploi de Rétention Wikimédia

Dans la branche locale d’intégration de l’Observatoire, le transport HTTP, le fournisseur de thèmes, le diagnostic des répliques et la séparation entre service Web et processus de calcul sont des composants ou des modèles à examiner. La collecte par article demande des requêtes et des dénominateurs propres à WikiRepère. Préserver les notices et vérifier la compatibilité des licences avant toute reprise de code.

| Donnée | Source de référence | Usage |
| --- | --- | --- |
| Révisions et annulations observées | MediaWiki, Wiki Replicas pour les lots | Séries d’activité, retraits observables et contrôles croisés |
| Consultations | API Pageviews de Wikimédia | Fréquentation et comparaison entre articles |
| Références | MediaWiki, Enterprise Structured Contents pour validation comparative | Inventaire bibliographique et confrontation à une révision de Cite Unseen |
| Thèmes | Classification par liens de Wikimédia | Constitution de la population candidate |
| Blocages publics | MediaWiki Blocks et Logevents, répliques après vérification des champs publics | Agrégats séparés par statut et chronologie |

## Appuis scientifiques et décisions de mesure

- [Johnson, Gerlach et Sáez-Trumper, 2021](https://arxiv.org/abs/2103.00068). Leur modèle classe les articles à partir de liens internes associés à des éléments Wikidata. Il fournit un point de départ pour les candidats des corpus. Documenter les scores faibles, contrôler manuellement un échantillon et publier la couverture, notamment pour les articles peu liés.
- [Yasseri et al., 2012](https://doi.org/10.1371/journal.pone.0038869). Leur définition passe par les annulations mutuelles. Afficher d’abord le nombre de modifications annulées et le volume analysable, avec la définition des balises retenues. Une annulation observée peut refléter plusieurs pratiques éditoriales et reste distincte d’une mesure de controverse ou de véracité.
- [Redi et al., 2019](https://arxiv.org/abs/1902.11116). Leur taxonomie étudie les raisons pour lesquelles une affirmation peut nécessiter une citation. Distinguer le besoin de citation, la présence de références et la présence de domaines classés par Cite Unseen. Chacune répond à une question différente.

Pour les cohortes de comparaison, échantillonner depuis une population candidate documentée et figée, avec une graine versionnée. Comparer l’article à des pages proches par thème, ancienneté, longueur et fréquentation quand le nombre d’observations le permet. Pour éviter une comparaison circulaire, mesurer la fréquentation de référence sur une fenêtre antérieure à celle dont on compare les vues. Documenter les recouvrements entre thèmes, les règles de départage et les valeurs manquantes. Tester d’abord cinq corpus pilotes de 100 articles et mesurer la couverture avant de passer à 500.

## Parcours produit

Une recherche par titre ou URL ouvre une fiche d’article. Elle présente la période, le référentiel sélectionné et les chiffres principaux. Chaque indicateur donne accès à son détail, à sa source et à son dénominateur. Un graphique montre la position de l’article dans son corpus. Les détails des références et la chronologie éditoriale se déplient sur demande. Les exports associent aux valeurs la révision, la fenêtre et la version du référentiel.

## Validation des données ouvertes et des comparaisons

Le bloc « Thématiques et corpus de référence » utilise le modèle `outlink-topic-model` de Wikimédia. Les scores du modèle indiquent la confiance d’une affectation thématique. Ils ne représentent pas une fraction du contenu de l’article.

Le [générateur](scripts/build_corpus.py) conserve le cadre d’échantillonnage, les exclusions, la graine et les articles tirés. Le cadre pilote est issu de cinq recherches `articletopic:` par thème, selon l’ancienneté aux deux extrêmes, le nombre de liens entrants aux deux extrêmes et un ordre aléatoire du moteur. Il effectue un tirage reproductible dans le cadre archivé. Le cadre reste un échantillon de l’index. Le nombre de liens entrants sert de proxy pour la visibilité, distinct des consultations. La taille des articles est recueillie pour évaluer la composition du référentiel. Le percentile utilise d’abord les articles dont la taille indexée est comprise entre un quart et quatre fois celle de la page étudiée. En dessous de 30 valeurs valides, le comparateur s’appuie sur le thème entier et indique ce périmètre. L’ajustement par fréquentation antérieure reste à évaluer.

Pour la période du 8 septembre au 6 décembre 2026, trois mesures sont comparées si 30 articles comparables au moins ont des observations complètes. Le taux de modifications marquées comme annulées est une proportion des modifications visibles avec balises publiques. La balise peut avoir été ajoutée après la date de la modification. Les actions d’annulation sont une série séparée. Les totaux de consultations utilisent les valeurs effectivement renvoyées pour le titre analysé. Une journée absente reste inconnue.

L’historique de blocage couvre les évènements publics du wiki local au plus tard à la fin de la période. Il est lancé jusqu’à 20 comptes enregistrés et donne son propre nombre de comptes couverts. Les blocages actuels ont une date de relevé séparée. Le moteur ne collecte aucun nom dans le rapport exporté.

### Corpus de recherche examinés

- [Wiki-Reliability](https://doi.org/10.1145/3404835.3463253) contient des révisions anglaises associées à des signaux de maintenance. Utilisable pour discuter d’un protocole de validation et des erreurs possibles des signaux. Les catégories décrivent des problèmes éditoriaux précis.
- [WikiFactCheck-English](https://aclanthology.org/2020.lrec-1.849/) associe des affirmations en anglais à des documents de preuve. Un bon candidat pour une évaluation séparée de la vérification d’affirmations. Le protocole est au niveau de l’affirmation et la transférabilité au français doit être vérifiée.
- [Kumar, West et Leskovec, 2016](https://dlab.epfl.ch/people/west/pub/Kumar-West-Leskovec_WWW-16.pdf) étudient les canulars sur Wikipédia. Leur corpus permet de concevoir des études historiques sur un type bien défini de manipulation.

La V1 ne télécharge aucun de ces jeux de recherche. Le corpus opérationnel compare des indicateurs de Wikipédia en français et emploie les sources Wikimédia décrites ci-dessus. Tout protocole d’évaluation de la désinformation ferait l’objet d’une définition, d’un contrôle des licences et d’un jeu de validation francophone distinct.

### Couverture du référentiel pilote

Version `fr-cirrus-54889315642a`, du 8 septembre au 6 décembre 2026 inclus. Les cinq corpus comptent chacun 100 articles. Un article figure dans deux thèmes, ce qui donne 499 pages distinctes. Les chiffres ci-dessous correspondent aux observations valides avant exclusion éventuelle de l’article analysé et avant regroupement par taille.

| Thème | Consultations | Modifications visibles | Taux de modifications marquées comme annulées |
| --- | ---: | ---: | ---: |
| Politique et institutions | 46 | 100 | 57 |
| Médecine et santé | 54 | 100 | 62 |
| Histoire | 51 | 100 | 71 |
| Sciences physiques | 46 | 100 | 53 |
| Biologie | 35 | 100 | 43 |

Le faible nombre d’observations complètes de consultations provient de séries avec des jours sans valeur renvoyée et de résultats indisponibles. Un article sans modification visible pendant la période a un volume d’éditions de zéro et un taux d’annulation sans objet. La [composition du référentiel](backend/wikimetron/data/corpus-fr-pilot.json) conserve les échantillons, les résultats et leurs états.
