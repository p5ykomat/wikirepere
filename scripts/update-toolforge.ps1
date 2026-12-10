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
        git -C $checkout -c "core.sshCommand='$gitSshPath'" push $gitLab "${revision}:refs/heads/main"
        if ($LASTEXITCODE -ne 0) { throw 'Le push vers GitLab a échoué. Vérifiez la clé ou la divergence des branches.' }
        Write-Host "Révision transmise à GitLab $revision"
        try {
            Invoke-Toolforge "become wikirepere toolforge build start $gitLabHttp --ref main"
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
        $state = Invoke-Toolforge "become wikirepere toolforge build show $BuildId"
        $state | Write-Host
        $report = $state -join "`n"
        if ($report -notmatch '(?mi)^\s*Status:\s*ok\s*$' -or
            $report -notmatch '(?mi)^\s*Ref:\s*main\s*$' -or
            $report -notmatch [regex]::Escape($gitLabHttp)) {
            throw 'La construction WikiRepère sur main doit être terminée avec le statut ok.'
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
        Invoke-Toolforge 'become wikirepere toolforge jobs restart wikirepere-worker'
        if ($LegacyWebservice) {
            Invoke-Toolforge 'become wikirepere toolforge webservice buildservice restart'
        } else {
            Invoke-Toolforge 'become wikirepere toolforge jobs restart webservice'
        }
        Invoke-Toolforge 'become wikirepere toolforge jobs list'
        Write-Host 'Vérifiez https://wikirepere.toolforge.org/health puis la page de méthode.'
    }
}
