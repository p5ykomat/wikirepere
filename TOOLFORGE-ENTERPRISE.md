# Essai Wikimedia Enterprise depuis Toolforge

Le [mode d’accès communautaire](https://meta.wikimedia.org/wiki/Wikimedia_Enterprise/Access) permet d’appeler Enterprise sans en-tête d’authentification depuis Toolforge. Le script interroge uniquement Structured Contents pour quatre titres publics de Wikipédia en français et enregistre la révision et les références envoyées par l’API.

Depuis PowerShell à la racine du clone, avec une clé SSH Toolforge disponible dans 1Password, lancer le script sur le bastion par l’entrée standard. Remplacer `IDENTIFIANT` par son compte Toolforge. Si le bastion renvoie un refus alors que le compte fonctionne, vérifier l’accès depuis un job Toolforge autorisé.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -LiteralPath '.\scripts\probe_enterprise.py' -Raw -Encoding UTF8 | & "$env:WINDIR\System32\OpenSSH\ssh.exe" -T IDENTIFIANT@login.toolforge.org "python3 -" | Set-Content -LiteralPath '.\enterprise-probe.json' -Encoding UTF8
```

Le script ne nécessite ni jeton Enterprise ni installation sur le bastion. Le fichier JSON est écrit sur l’ordinateur local. Depuis le clone, avec les dépendances Python de `backend/requirements.txt` installées dans l’environnement actif, lancer la comparaison.

```powershell
python scripts/probe_enterprise.py --compare enterprise-probe.json
```

La comparaison demande à MediaWiki la révision exacte indiquée par Enterprise. Elle affiche les volumes et les URL propres à chaque extraction. Elle examine les valeurs URL complètes dans les objets de référence et ne déduit pas de correspondance note par note. Un écart nécessite une vérification des références nommées, archives et modèles avant de conclure à une différence de couverture. Un refus HTTP ou un résultat incomplet reste visible dans la sortie. Structured Contents reste une source expérimentale jusqu’à validation de ses résultats.

## Validation complète depuis PowerShell

Générer le fichier autonome avec `python scripts/build_toolforge_validation.py .cache/wikirepere-toolforge-test.py`. Copier ce fichier dans Téléchargements sur l’ordinateur professionnel. Le kit inclut le code du worker, une petite fixture de reprise et les dépendances à installer dans le seul environnement virtuel de test.

Déverrouiller 1Password. Dans PowerShell, exécuter chaque ligne.

```powershell
$ssh = Join-Path $env:WINDIR 'System32\OpenSSH\ssh.exe'
$kit = Join-Path $env:USERPROFILE 'Downloads\wikirepere-toolforge-test.py'
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -LiteralPath $kit -Raw -Encoding UTF8 -ErrorAction Stop | & $ssh -T mathieudenelwmfr@login.toolforge.org "become wikimedia-retention python3 -"
```

Le transfert affiche une ligne `WR=/data/project/wikimedia-retention/wikirepere-validation-…`. Elle désigne le dossier privé créé pour cet essai. Ouvrir la session interactive depuis le même PowerShell.

```powershell
& $ssh mathieudenelwmfr@login.toolforge.org
```

Depuis l’invite Linux, exécuter `become wikimedia-retention`, puis coller la ligne complète `WR=…`. Le résultat de `ls "$WR/run.sh"` doit être le chemin du script de test.

```bash
toolforge jobs run wr-ent-check --image python3.11 --mount=all --command "bash $WR/run.sh enterprise" --wait
toolforge jobs logs wr-ent-check
```

Vérifier quatre lignes avec l’état `ok`, une révision par ligne et `ENTERPRISE_OK`. Le JSON de comparaison peut être lu avec `less "$WR/enterprise-comparison.json"`. Le succès atteste que les quatre réponses ont pu être comparées aux révisions exactes de MediaWiki. Des différences entre les URL restent possibles et figurent dans ce fichier.

```bash
toolforge jobs run wr-worker-first --image python3.11 --mount=all --command "bash $WR/run.sh first" --wait
toolforge jobs logs wr-worker-first
```

Le résultat attendu est `CHECKPOINT_OK` avec `processed=1`. Le processus enfant a été interrompu volontairement après le premier article fictif.

```bash
toolforge jobs run wr-worker-resume --image python3.11 --mount=all --command "bash $WR/run.sh resume" --wait
toolforge jobs logs wr-worker-resume
```

Le résultat attendu est `RESUME_OK` avec `processed=2` et `first_preserved=yes`. L’identifiant de tâche doit être identique à celui du premier job. Les deux jobs exécutent le vrai worker de WikiRepère avec des réponses de collecte simulées pour rendre l’interruption déterministe. Ils utilisent le même dossier de tâches sur le volume partagé.

Si les logs via la CLI sont indisponibles, essayer les fichiers `wr-ent-check.out`, `wr-worker-first.out` et `wr-worker-resume.out` dans le dossier du compte de service. Si le montage, l’installation ou un test échoue, vérifier les logs et reprendre à cette étape. Pour refaire un test depuis le début, générer un nouveau dossier via l’envoi PowerShell et choisir de nouveaux noms de jobs.
