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
