# Exécution locale et préparation de Toolforge

WikiRepère est un fork de [Wikimetron 2.0](https://github.com/opinionscience/wikimetron2.0). La licence et les crédits amont s’appliquent, selon [la licence](license.md). Le stockage des tâches sur fichier reprend le principe de l’Observatoire de Rétention Wikimédia, avec remplacement atomique et verrou de processus pour le mode Toolforge.

## En local

Lancer FastAPI depuis le répertoire `backend`, avec Python 3.11 et les dépendances de `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python -m uvicorn wikimetron.api.main:app --host 127.0.0.1 --port 8200
```

Dans un autre terminal, depuis `frontend`, lancer le frontend avec Node et npm.

```sh
npm ci
npm start
```

Le port de développement par défaut de Create React App est 3000. Le backend autorise aussi ce port en développement local. Ouvrir le site affiché par npm. Pour les tests, exécuter `python -m pytest -q` depuis `backend` et `npm test -- --watchAll=false` depuis `frontend`.

## Traitements et vérifications avant publication

1. Vérifier Enterprise avec le [test prévu pour Toolforge](TOOLFORGE-ENTERPRISE.md). Les mesures publiques continuent de reposer sur MediaWiki, Pageviews, Lift Wing et Cite Unseen.
2. Construire l’image depuis le dépôt public GitLab. Le `Procfile` expose le service Web `web` et le worker `wikirepere-worker`. Lancer les deux avec `--mount=all` sous le même compte d’outil et une seule instance du worker. Le script de démarrage définit les chemins de tâches et de cache sous `TOOL_DATA_DIR`. Le worker reprend une tâche interrompue au dernier article enregistré.
3. Le script de démarrage utilise par défaut le dépôt GitLab comme contact du User-Agent. Pour une installation de test hors Toolforge, définir `WIKIREPERE_DATA_DIR`. Le référentiel livré est utilisé par défaut et peut être remplacé via `WIKIREPERE_CORPUS_FILE`. Les tâches terminées expirées sont purgées lors des soumissions.
4. Mettre à jour un corpus depuis la racine du dépôt avec `python scripts/build_corpus.py --output chemin/vers/corpus.json --period AAAA-MM-JJ AAAA-MM-JJ` et conserver la période et la version du référentiel. Le même fichier permet de reprendre les mesures interrompues. Préférer un nouveau fichier pour une nouvelle période.

Les requêtes directes de séries temporelles restent disponibles pour les clients existants avec une indication de couverture. L’interface de résultats réutilise les séries déjà récupérées pendant l’analyse.

## Publier sur Toolforge

Le code est repris depuis le [dépôt GitHub de WikiRepère](https://github.com/p5ykomat/wikirepere). Créer le compte d’outil `wikirepere` sur [Toolsadmin](https://toolsadmin.wikimedia.org/), puis créer le dépôt GitLab depuis la fiche de ce compte.

### Catalogue du scanner de liens

Le registre `SOURCES` de `backend/wikimetron/public_sources.py` donne un identifiant, une portée, un rôle et un format à chaque liste. L’activation de la version crée le job Toolforge `wikirepere-sources` avec `@daily` et lance un premier relevé. Le job enregistre ses résultats dans `wikirepere-cache/public-sources.json` sur le volume partagé. Le scanner est sur `/liens` et le catalogue est accessible via `GET /api/public-sources`. Le catalogue de blocages locaux suit Wikipédia en français, tandis qu’un scan lit les listes locales du wiki de l’article.

Pour ajouter une liste, vérifier sa provenance, son statut, son périmètre et son format. Une liste éditoriale publique hébergée sur un wiki peut utiliser `domain-lines` si elle contient un domaine ASCII par ligne et des commentaires facultatifs précédés de `#`. L’ajout de son entrée à `SOURCES` l’intègre au scanner après le premier relevé. Une page de demandes peut utiliser `revision` pour suivre ses modifications. Vérifier la première collecte et une correspondance connue avant de publier.

Depuis le clone local, ajouter le dépôt GitLab indiqué par Toolsadmin et pousser la branche `main`.

```powershell
git remote add toolforge git@gitlab-ssh.wikimedia.org:toolforge-repos/wikirepere.git
git push -u toolforge main
git rev-parse HEAD
git ls-remote toolforge refs/heads/main
```

Sous le compte d’outil `wikirepere`, construire le commit de GitLab et relever le nom exact de l’image dans la liste.

```bash
toolforge build start https://gitlab.wikimedia.org/toolforge-repos/wikirepere.git --ref main
toolforge build show
toolforge jobs images
```

Une fois la construction réussie, lancer le worker et le site. La variable `IMAGE` doit correspondre au nom affiché par Toolforge.

```bash
IMAGE='tool-wikirepere/tool-wikirepere:latest'
toolforge jobs run wikirepere-worker --image "$IMAGE" --mount=all --command wikirepere-worker --continuous
toolforge jobs run --webservice --image "$IMAGE" --mount=all --port 8000 --health-check-http /health
toolforge jobs list
```

Vérifier `/health`, ouvrir la page de méthode, puis lancer une analyse complète et télécharger le CSV. Cette dernière étape contrôle la communication entre le service Web et le worker via le volume partagé.

### Mettre à jour un outil existant depuis PowerShell

Avec une clé SSH disponible dans 1Password, ouvrez PowerShell dans le clone WikiRepère. Pour le retrouver, vous pouvez ouvrir son dossier dans l’Explorateur, saisir PowerShell dans la barre d’adresse puis valider. Récupérez d’abord la révision validée publiée sur GitHub pour disposer du script.

```powershell
git pull --ff-only origin main
powershell -NoProfile -File .\scripts\update-toolforge.ps1
```

Le script transmet le commit GitHub à GitLab sans écraser un historique divergent, lui associe un tag de révision et construit ce tag sur Toolforge via SSH. Relevez le Build ID affiché et attendez son statut `ok`. Si le suivi des journaux est interrompu, utilisez `-Step Status` pour voir l’état du build.

```powershell
powershell -NoProfile -File .\scripts\update-toolforge.ps1 -Step Status
powershell -NoProfile -File .\scripts\update-toolforge.ps1 -Step Activate -BuildId 'COPIER-ICI-LE-BUILD-ID'
```

La commande Activate exige une construction réussie du tag exact. Elle installe ou redémarre le job dédié MiniLM sur l’image Toolforge python3.13, puis redémarre le worker et le site existants. Ajoutez `-LegacyWebservice` uniquement si le site a été configuré avec `toolforge webservice` au lieu de `toolforge jobs run --webservice`. Le script conserve les paramètres des services. En cas de divergence GitLab, récupérez et examinez ses commits avant de choisir une fusion.

Le job wikirepere-minilm installe des paquets extraits de Debian 13 dans son dossier privé. Le manifeste conserve les URL, versions et SHA-256. L’application continue à proposer des rapprochements par mots pendant son démarrage et affiche la provenance du rapprochement. Utilisez `toolforge jobs show wikirepere-minilm` et le point de contrôle `/health`, dont le champ `report_revision` vaut 6 pour cette version. L’analyse, la découverte et la veille sont accessibles sur `/analyser`, `/decouvrir` et `/direct`.

L’activation démarre aussi le job continu `wikirepere-live`. Il maintient une connexion à EventStreams et écrit un relevé glissant dans le stockage partagé. Le service web lit ce relevé via `/api/live`. Contrôlez le démarrage avec `toolforge jobs show wikirepere-live` et le statut `live` de la réponse API.
