[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $files = @(git -c core.quotepath=false ls-files --cached --others --exclude-standard | Sort-Object -Unique)
    if ($LASTEXITCODE -ne 0) { throw 'Could not enumerate project files.' }
    # Match credential-shaped values. SQL role names, placeholders and partial tokens are legitimate source.
    $patterns = @(
        '\bgsk_[A-Za-z0-9]{20,}\b',
        '\bsb_secret_[A-Za-z0-9_-]{15,}\b',
        '\beyJ[A-Za-z0-9_-]{9,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{15,}\b',
        '(?i)\bservice_role\s*[:=]\s*[''"]?[A-Za-z0-9._-]{32,}'
    )
    $found = $false
    foreach ($file in $files) {
        if ($file -match '(^|/)\.env(?:$|\.)' -and $file -notmatch '\.env\.example$') {
            Write-Host "FAIL  environment file: $file"
            $found = $true
        } elseif ((Test-Path -LiteralPath $file -PathType Leaf) -and
            (Select-String -LiteralPath $file -Pattern $patterns -Quiet)) {
            Write-Host "FAIL  credential-shaped value in $file"
            $found = $true
        }
    }
    if ($found) { exit 1 }
    Write-Host "PASS  scanned $($files.Count) repository files"
} finally {
    Pop-Location
}
