[CmdletBinding()]
param(
    [ValidateSet('Build', 'Status', 'Activate')]
    [string]$Step = 'Build',
    [string]$ToolforgeUser = 'mathieudenelwmfr',
    [ValidatePattern('^[a-z0-9][a-z0-9-]+$')]
    [string]$BuildId,
    [switch]$LegacyWebservice
)

$ErrorActionPreference = 'Stop'
if ($ToolforgeUser -notmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]*$') {
    throw 'Identifiant Toolforge invalide.'
}
$wikiRepereSsh = Join-Path $env:WINDIR 'System32\OpenSSH\ssh.exe'
$gitSshPath = $wikiRepereSsh.Replace('\', '/')
if (-not (Test-Path -LiteralPath $wikiRepereSsh -PathType Leaf)) {
    throw 'OpenSSH Windows est introuvable.'
}
$gitLab = 'git@gitlab-ssh.wikimedia.org:toolforge-repos/wikirepere.git'
$gitLabHttp = 'https://gitlab.wikimedia.org/toolforge-repos/wikirepere.git'
$bastion = "$ToolforgeUser@login.toolforge.org"

function Invoke-Toolforge([string]$Command) {
    & $wikiRepereSsh -T $bastion $Command
    if ($LASTEXITCODE -ne 0) { throw "Toolforge a renvoyé le code $LASTEXITCODE." }
}

switch ($Step) {
    'Build' {
        $checkout = Split-Path -Parent $PSScriptRoot
        $githubHead = git -C $checkout ls-remote --exit-code https://github.com/p5ykomat/wikirepere.git refs/heads/main
        if ($LASTEXITCODE -ne 0) { throw 'La branche main de GitHub est inaccessible.' }
        $revision = ($githubHead -split '\s+')[0]
        if ($revision -notmatch '^[a-f0-9]{40}$') { throw 'Révision GitHub non reconnue.' }
        git -C $checkout fetch https://github.com/p5ykomat/wikirepere.git main
        if ($LASTEXITCODE -ne 0) { throw 'Impossible de récupérer GitHub.' }
        if ((git -C $checkout rev-parse FETCH_HEAD) -ne $revision) { throw 'GitHub a changé pendant la récupération. Relancez la commande.' }
        $tag = "wikirepere-$revision"
        git -C $checkout -c "core.sshCommand='$gitSshPath'" push --atomic $gitLab "${revision}:refs/heads/main" "${revision}:refs/tags/$tag"
        if ($LASTEXITCODE -ne 0) { throw 'Le push vers GitLab a échoué. Vérifiez la clé ou la divergence des branches.' }
        Write-Host "Révision transmise à GitLab $revision"
        try {
            Invoke-Toolforge "become wikirepere toolforge build start $gitLabHttp --ref $tag"
        } catch {
            Write-Warning 'La commande de construction ou le suivi des journaux a échoué. Vérifiez avec -Step Status.'
            throw
        }
        Invoke-Toolforge 'become wikirepere toolforge build show'
    }
    'Status' {
        $command = 'become wikirepere toolforge build show'
        if ($BuildId) { $command = "$command $BuildId" }
        Invoke-Toolforge $command
    }
    'Activate' {
        if (-not $BuildId) { throw 'Indiquez le Build ID affiché par -Step Status.' }
        $checkout = Split-Path -Parent $PSScriptRoot
        $githubHead = git -C $checkout ls-remote --exit-code https://github.com/p5ykomat/wikirepere.git refs/heads/main
        if ($LASTEXITCODE -ne 0) { throw 'La branche main de GitHub est inaccessible.' }
        $revision = ($githubHead -split '\s+')[0]
        if ($revision -notmatch '^[a-f0-9]{40}$' -or (git -C $checkout rev-parse HEAD) -ne $revision) {
            throw 'Mettez d''abord le clone à jour avec la version GitHub validée.'
        }
        $tag = "wikirepere-$revision"
        $state = Invoke-Toolforge "become wikirepere toolforge build show $BuildId"
        $state | Write-Host
        $report = $state -join "`n"
        if ($report -notmatch '(?mi)^\s*Status:\s*ok\s*$' -or
            $report -notmatch ('(?mi)^\s*Ref:\s*(refs/tags/)?' + [regex]::Escape($tag) + '\s*$') -or
            $report -notmatch [regex]::Escape($gitLabHttp)) {
            throw 'La construction de la révision GitHub exacte doit être terminée avec le statut ok.'
        }
        $latest = Invoke-Toolforge 'become wikirepere toolforge build show'
        if (($latest -join "`n") -notmatch ("(?mi)^\s*Build ID:\s*" + [regex]::Escape($BuildId) + '\s*$')) {
            throw 'Ce build ne correspond plus à la dernière construction.'
        }
        Invoke-Toolforge 'become wikirepere toolforge jobs show wikirepere-worker'
        if ($LegacyWebservice) {
            Invoke-Toolforge 'become wikirepere toolforge webservice status'
        } else {
            Invoke-Toolforge 'become wikirepere toolforge jobs show webservice'
        }
        $deploy = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'deploy-minilm.sh') -Raw -Encoding UTF8 -ErrorAction Stop) -replace '\r',''
        ($deploy.TrimEnd() + "`n# end") | & $wikiRepereSsh -T $bastion "become wikirepere bash -s -- $revision"
        if ($LASTEXITCODE -ne 0) { throw 'Le job MiniLM n''a pas pu être démarré.' }
        Invoke-Toolforge 'become wikirepere toolforge jobs restart wikirepere-worker'
        if ($LegacyWebservice) {
            Invoke-Toolforge 'become wikirepere toolforge webservice buildservice restart'
        } else {
            Invoke-Toolforge 'become wikirepere toolforge jobs restart webservice'
        }
        Invoke-Toolforge "become wikirepere bash -lc 'if toolforge jobs show wikirepere-live >/dev/null 2>&1; then toolforge jobs restart wikirepere-live; else toolforge jobs run wikirepere-live --image tool-wikirepere/tool-wikirepere:latest --mount=all --continuous --command wikirepere-live; fi'"
        Invoke-Toolforge "become wikirepere bash -lc 'if ! toolforge jobs show wikirepere-sources >/dev/null 2>&1; then toolforge jobs run wikirepere-sources --image tool-wikirepere/tool-wikirepere:latest --mount=all --schedule @daily --timeout 300 --command wikirepere-sources; fi && toolforge jobs restart wikirepere-sources'"
        Invoke-Toolforge 'become wikirepere toolforge jobs list'
        $healthOk = $false
        for ($attempt = 0; $attempt -lt 12; $attempt++) {
            try {
                $health = Invoke-RestMethod -Uri 'https://wikirepere.toolforge.org/health' -TimeoutSec 5
                if ($health.status -eq 'healthy' -and $health.editorial_models -eq 1 -and $health.report_revision -eq 6) {
                    $healthOk = $true
                    break
                }
            } catch {
                Write-Verbose $_.Exception.Message
            }
            Start-Sleep -Seconds 5
        }
        if (-not $healthOk) { throw 'La nouvelle version du site ne répond pas encore sur /health.' }
        Write-Host 'Nouvelle version vérifiée sur https://wikirepere.toolforge.org/health'
        $checkMiniLM = @'
for attempt in {1..18}; do
    if find wikirepere-semantic/ready -maxdepth 0 -mmin -0.3 -print -quit 2>/dev/null | grep -q ready; then
        echo 'MiniLM pret'
        exit 0
    fi
    sleep 5
done
toolforge jobs show wikirepere-minilm
exit 1
# end
'@
        ($checkMiniLM -replace '\r','') | & $wikiRepereSsh -T $bastion  'become wikirepere bash -s'
        if ($LASTEXITCODE -ne 0) { throw 'MiniLM ne signale pas encore sa disponibilité.' }
        for ($attempt = 0; $attempt -lt 12; $attempt++) {
            try {
                $live = Invoke-RestMethod -Uri 'https://wikirepere.toolforge.org/api/live' -TimeoutSec 5
                if ($live.status -eq 'live') {
                    Write-Host 'Flux Wikimedia actif'
                    return
                }
            } catch {
                Write-Verbose $_.Exception.Message
            }
            Start-Sleep -Seconds 5
        }
        Invoke-Toolforge 'become wikirepere toolforge jobs show wikirepere-live'
        throw 'Le site est en ligne. Le flux Wikimedia ne signale pas encore sa disponibilité.'
    }
}
