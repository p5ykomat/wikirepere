# Audit des modèles et services pour WikiRepère

Vérification du 10 décembre 2026. Cette note couvre les modèles envisagés pour les rapprochements d’affirmations et l’analyse éditoriale. Elle couvre aussi les dépendances du test CPU MiniLM et les interfaces Wikimédia envisagées.

## Règles d’hébergement

Les conditions de Wikimédia Cloud Services prévoient les projets d’analyse liés aux projets Wikimédia et exigent des logiciels sous licence open source et des contenus réutilisables. Le code d’un service permanent doit être accessible. Un job ponctuel exécuté sous le compte de l’outil et mesuré dans ses quotas correspond au mode de fonctionnement documenté de Toolforge. Le cadre publié permet cet usage sous ces conditions. Le succès technique d’un job indique que l’environnement a pu l’exécuter. [Conditions, sections 4 et 6](https://wikitech.wikimedia.org/wiki/Wikitech:Cloud_Services_Terms_of_use#4._Prohibited_uses) · [Règles Toolforge](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Rules) · [Quotas](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Kubernetes#Quotas_and_Resources)

WikiRepère distribue son code sous GNU AGPL v3 ou ultérieure. Le dépôt GitHub a été vérifié public sans authentification. Les artefacts de modèle conservent leur licence d’origine et leurs notices. Les extraits de Wikipédia conservent leurs liens de révision et leur attribution. Pour le test déjà préparé, le serveur télécharge les fichiers du modèle et effectue le calcul dans le job Toolforge. Aucun extrait ni renseignement d’utilisateur n’est transmis à Hugging Face par ce script. Les règles sur les services tiers s’appliqueraient à une architecture différente qui leur transmettrait des entrées. [Code et licence](LICENSE) · [Dépôt public WikiRepère](https://github.com/p5ykomat/wikirepere) · [Politique des ressources tierces](https://wikitech.wikimedia.org/wiki/Wikitech:Cloud_Services_Cross_Site_Policy) · [Attribution des contenus](https://enterprise.wikimedia.com/docs/best-practices/#attributing-wikimedia-project-content)

## Poids de modèles et faisabilité

| Artefact vérifié | Licence déclarée | Usage envisagé et état |
| --- | --- | --- |
| [Paraphrase Multilingual MiniLM L12](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42) | Apache 2.0 | Rapprocher des extraits. Variante ONNX quantifiée AVX2 et empreinte de modèle fixées. Le job de quatre phrases a réussi sur Toolforge. Le lot complet a été exécuté en local. |
| [MiniLMv2 L6 MNLI-XNLI](https://huggingface.co/MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli/tree/0a71e92a985b6e1ad1828cf67ce9c459639c1dca) | MIT | Comparer deux affirmations. Export ONNX publié. La fiche du miroir du [poids intermédiaire](https://huggingface.co/nreimers/mMiniLMv2-L6-H384-distilled-from-XLMR-Large) n’indique pas de licence distincte. Préférer un candidat dont la chaîne est plus explicite pour une intégration permanente. |
| [mDeBERTa XNLI multilingue](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7/tree/b5113eb38ab63efdd7f280f8c144ea8b13f978ce) | MIT, texte fourni | Candidat de comparaison des affirmations. La [base Microsoft](https://huggingface.co/microsoft/mdeberta-v3-base) déclare MIT. Export quantifié publié. Consommation et pertinence francophone à mesurer. |
| [Multilingual E5-small](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) | MIT | Chercher les discussions proches d’un extrait. Export ONNX standard disponible. Le fichier INT8 publié cible AVX-512 VNNI et demanderait une vérification matérielle, ou le choix de l’export standard. |
| [GLiNER multi-v2.1](https://huggingface.co/urchade/gliner_multi-v2.1/tree/443d26d654e0324125a96bebd8e796c14ff2efe6) | Apache 2.0 | Extraire les entités nommées dans le contenu. La [configuration](https://huggingface.co/urchade/gliner_multi-v2.1/blob/main/gliner_config.json) désigne mDeBERTa MIT. La [bibliothèque GLiNER](https://github.com/urchade/GLiNER/blob/main/pyproject.toml) déclare Apache 2.0 et ajoute une pile distincte. Aucun paquet d’exécution GLiNER n’a été sélectionné pour WikiRepère. |
| [BGE Reranker v2 M3](https://huggingface.co/BAAI/bge-reranker-v2-m3/tree/953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e) | Apache 2.0 | Réordonner des passages candidats. Rapport coût et intérêt à évaluer après le test avec E5. Aucun paquet d’exécution BGE n’a été sélectionné. |

Une carte et une licence de modèle renseignent sur la réutilisation des poids concernés. La composition de la pile, la consommation et les résultats éditoriaux s’évaluent séparément pour chaque intégration. Les modèles NLI évaluent une relation entre deux textes, avec un résultat qui peut se tromper sur les dates, les attributions et les négations.

## Dépendances du banc d’essai CPU MiniLM

Contrôle des métadonnées et notices des wheels ciblant CPython 3.11 et Linux x86-64, et des marqueurs de plate-forme applicables. Les versions ci-dessous représentent la résolution observée le 10 décembre, à distinguer d’un verrou de production. Les deux dépendances explicitement épinglées par le banc initial étaient ONNX Runtime et Tokenizers. La solution Debian retenue pour la suite est décrite plus bas.

| Dépendance | Version résolue | Licence déclarée ou notice |
| --- | --- | --- |
| ONNX Runtime | 1.21.1 | MIT, notice tierce dans le paquet |
| Tokenizers | 0.21.0 | Apache 2.0 |
| NumPy | 2.4.6 | BSD et composants embarqués avec notices distinctes, notamment OpenBLAS et bibliothèques d’exécution GCC |
| coloredlogs, humanfriendly | 15.0.1, 10.1 | MIT |
| FlatBuffers | 25.12.19 | Apache 2.0 |
| packaging | 26.4 | Apache 2.0 ou BSD-2-Clause |
| protobuf | 7.37.0 | BSD-3-Clause |
| SymPy, mpmath | 1.14.0, 1.3.0 | BSD |
| huggingface-hub, hf-xet | 0.36.2, 1.8.2 | Apache 2.0 |
| filelock | 4.4.2 | MIT |
| fsspec | 2026.9.0 | BSD-3-Clause |
| PyYAML | 6.0.4 | MIT |
| Requests | 2.34.2 | Apache 2.0 |
| tqdm | 4.70.1 | MPL 2.0 et MIT |
| typing-extensions | 4.16.0 | PSF 2.0 |
| certifi | 2026.11.20 | MPL 2.0 |
| charset-normalizer, urllib3 | 3.5.3, 2.8.0 | MIT |
| idna | 3.21 | BSD-3-Clause |

Colorama et pyreadline3 ont été proposés par le résolveur exécuté sous Windows. Les marqueurs de leurs parents les écartent sur Linux. hf-xet a été contrôlé séparément car le marqueur x86_64 le fait intervenir sur la cible Linux. L’inventaire porte sur le banc d’inférence et ne couvre pas l’ensemble des dépendances de WikiRepère.

Le manifeste ELF des trois bibliothèques ONNX Runtime de ce paquet CPU montre des liens dynamiques vers les bibliothèques système GNU et aucune bibliothèque MKL ou CUDA incluse ou liée de façon dynamique. La notice consolidée cite tout de même les conditions Intel MKL et celles du vérificateur de tests de RapidJSON. Une mention dans une notice globale ne démontre pas la présence d’un composant dans le paquet CPU et la lecture des liens dynamiques ne couvre pas les composants liés statiquement. Pour un choix durable qui exige une provenance complète, vérifier le manifeste de composition de l’artefact exact ou produire un build CPU depuis la recette source avec les options et composants documentés. Les notices jointes au wheel NumPy couvrent notamment OpenBLAS et les exceptions spécifiques des bibliothèques GCC. [Wheel CPU](https://pypi.org/project/onnxruntime/1.21.1/) · [Notice ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/v1.21.1/ThirdPartyNotices.txt) · [Tokenizers](https://github.com/huggingface/tokenizers/blob/v0.21.0/LICENSE) · [NumPy](https://github.com/numpy/numpy/blob/main/LICENSE.txt) · [FlatBuffers](https://github.com/google/flatbuffers/blob/v25.12.19/LICENSE)

## Services Wikimédia à examiner

- **Lift Wing, classification par sujet.** Le code utilise déjà `outlink-topic-model` pour proposer des thèmes. C’est la couche de classement thématique à conserver. `frwiki-articlequality` peut servir de référence structurelle lors d’une étude séparée. [Catalogue Lift Wing](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing#Current_Inference_Services)
- **Lift Wing, signaux éditoriaux.** `revertrisk-multilingual` est un signal de probabilité de révocation. L’examiner sur des révisions avant que leur issue soit connue et le comparer ensuite aux annulations constatées. Son intérêt se mesure sur les cas supplémentaires détectés. [Modèle RevertRisk](https://meta.wikimedia.org/wiki/Machine_learning_models/Production/Multilingual_revert_risk) · [Accès externe et limites](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/API/External_usage)
- **Lift Wing, résumé guidé.** Le service public `llm-qwen3-14b` est documenté. Un usage pertinent serait de résumer les arguments d’un fil public à partir des passages fournis et de conserver les identifiants de preuves. Une appréciation doit être évaluée sur la fidélité des citations et les omissions. [API des modèles de langage](https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/Large_Language_Models) · [Poids Qwen3-14B-FP8](https://huggingface.co/Qwen/Qwen3-14B-FP8)
- **Wikimédia Enterprise, contenu structuré.** L’accès communautaire est documenté depuis Toolforge sans en-tête d’autorisation. Un précédent job a confirmé l’accès au contenu structuré. Comparer les références et sections d’Enterprise avec MediaWiki à numéro de révision identique. Pour le flux Realtime, la documentation générale décrit l’offre avec jeton, tandis que Meta-Wiki décrit un accès communautaire aux points d’accès Enterprise. L’accès et le schéma de ce flux précis restent à vérifier avant de le prendre comme dépendance. [Accès communautaire](https://meta.wikimedia.org/wiki/Wikimedia_Enterprise/Access) · [Structured Contents](https://enterprise.wikimedia.com/api/structured-contents/) · [Realtime](https://enterprise.wikimedia.com/docs/realtime/)
- **Enterprise, signaux de crédibilité.** Les champs `RevertRisk`, `ReferenceRisk` et `ReferenceNeed` sont des prédictions issues de Lift Wing, livrées avec les données Enterprise. Ils renseignent respectivement sur la révocation, le retrait d’une référence et le besoin de citations. Contrôler leur disponibilité sur les révisions françaises et compter une seule fois un signal présent dans deux interfaces. [Définitions et couverture](https://enterprise.wikimedia.com/docs/credibility-signals/)
- **EventStreams et MediaWiki.** Le flux public sert à repérer les révisions nouvelles. MediaWiki fournit le diff public et les informations éditoriales d’une révision. La détection d’une annulation réclame une observation ultérieure. Ces sources permettent de commencer indépendamment de la couverture Enterprise. [Flux public](https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams_HTTP_Service) · [API Compare](https://www.mediawiki.org/wiki/API:Compare)

Ordre de travail retenu pour la suite, après validation. D’abord l’identification exacte des récurrences à partir des diffs et des URL, puis la comparaison francophone d’un modèle de rapprochement et d’un modèle NLI, enfin l’évaluation des champs Enterprise et des résumés de discussion sur des révisions et fils comparables. Aucun job de modèle sur Toolforge n’a été lancé dans le cadre de cet audit.

## Solution retenue pour le test des 75 extraits

Le banc d’essai utilise le paquet CPU Debian `python3-onnxruntime 1.21.0+dfsg-1` et son paquet de bibliothèques correspondant dans `trixie/main`, avec Python 3.13. Debian publie la recette, les sources et le relevé des licences. La recette amd64 utilise notamment les bibliothèques CPU libres oneDNN et XNNPACK de Debian. Le paquet source Debian exclut des fichiers de test et des poids amont dont la provenance était insuffisante. Le modèle MiniLM distribué sous Apache 2.0 est un fichier séparé, dont le script vérifie l’empreinte. [Paquet Debian](https://packages.debian.org/trixie/python3-onnxruntime) · [Sources et recette Debian](https://packages.debian.org/source/trixie/onnxruntime) · [Notices du paquet](https://metadata.ftp-master.debian.org/changelogs/main/o/onnxruntime/onnxruntime_1.21.0%2Bdfsg-1_copyright)

Le lanceur embarque les URL, versions et SHA-256 de 25 paquets de `trixie/main`, relevés dans l’index APT vérifié. Chaque paquet est contrôlé puis extrait dans le dossier temporaire du job. Les deux fichiers du modèle sont téléchargés depuis une révision figée et contrôlés. Le job ne nécessite ni privilège administrateur, ni paquet pip, ni image personnalisée, ni changement du service Web. La variante est destinée à l’image Toolforge `python3.13`. [Image Python de Toolforge](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Python)

SentencePiece, fourni par Debian, produit exactement les mêmes identifiants de jetons que le tokenizer de l’essai initial sur les 75 extraits. Le script exige la même empreinte des entrées avant l’inférence. Dans une réplique Debian 13 isolée exécutée sans privilèges, les 2 716 paires interarticles donnent le même classement des sept premières paires et un écart maximal de score arrondi de 0 au millionième. Le calcul a pris 3,56 secondes et le processus a culminé à 321,7 Mio. Le paquet Debian émet des messages de double enregistrement de schéma au chargement. Le lanceur décompte cette famille précise d’avis après un calcul réussi et conserve les autres messages. Les mesures sur le cluster Toolforge restent à obtenir avec le job ponctuel.

## Parcours multimodèle à préparer après le test

- **Établir les faits observables.** Les diffs MediaWiki et l’URL ou le passage exact restent les preuves. L’analyse peut détecter les récurrences exactes avant de lancer un rapprochement sémantique. Les références structurées d’Enterprise sont rattachées uniquement à la même révision que les preuves, avec une indication de couverture.
- **Faire travailler les modèles sur des questions complémentaires.** MiniLM ou E5 propose des passages proches. Un modèle NLI examine ces paires pour distinguer l’accord, la contradiction et les cas indéterminés. Lift Wing attribue le thème et peut, à la demande, résumer une discussion avec liens vers les messages utilisés. Les trois signaux éditoriaux d’Enterprise enrichissent la lecture lorsqu’ils sont présents. Un signal issu à la fois de Lift Wing et d’Enterprise est compté une seule fois.
- **Afficher l’avancement de chaque calcul.** Le worker expose l’étape, l’état et le nombre d’éléments traités sur le total connu. L’interface peut montrer « 42 sur 75 extraits, 56 % », puis « 8 sur 12 paires examinées, 67 % ». Un indicateur d’attente accompagne un chargement ou une réponse d’API dont la durée reste inconnue. Les étapes réellement indépendantes peuvent s’exécuter en parallèle avec une concurrence bornée.
- **Conserver les nuances et la provenance dans le rapport.** Chaque bloc, résultat JSON et export CSV porte la source, le modèle et sa version, la licence, l’unité traitée, la couverture et les liens vers les preuves. Une divergence entre modèles reste visible. Une étape indisponible garde son statut. La page « Comment ça marche ? » détaille le rôle des modèles effectivement intégrés, leurs limites, leurs licences et les liens vers le code et les fiches utilisées.
- **Évaluer avant d’activer en production.** Constituer un petit jeu francophone relu manuellement avec des passages identiques, des paraphrases, des sujets proches mais différents et des contradictions. Comparer les erreurs et la couverture par usage, et mesurer temps et mémoire. Les modèles complémentaires peuvent être activés chacun pour la question sur laquelle il apporte un résultat vérifiable.

## Implémentation de la nouvelle version

Le rapport appelle Qwen sur Lift Wing pour comparer les extraits et synthétiser les discussions échantillonnées. MiniLM propose les paires par proximité et la comparaison de texte repère en parallèle les répétitions exactes. Un rapprochement par mots prend le relais quand le job MiniLM est indisponible. Les références et les scores disponibles d’Enterprise sont rattachés à la révision exacte. Les recherches documentaires sur E5, GLiNER, BGE et mDeBERTa restent des pistes distinctes dans cet audit. Les champs et modèles présents dans l’interface sont décrits dans « Comment ça marche ? ».

Le job MiniLM de longue durée réutilise la solution Debian vérifiée sur le lot des 75 extraits. Les nouveaux calculs se font dans un processus dédié, et le manifeste versionné fixe les paquets et leurs empreintes. L’interface montre la progression par nombre d’articles ou lots terminés. Les tâches indépendantes sont limitées à trois threads. MiniLM et Qwen gardent des fonctions distinctes dans le rapport, avec leurs preuves et leurs statuts.
