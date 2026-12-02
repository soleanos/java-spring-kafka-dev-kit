$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Get-Command mise -ErrorAction SilentlyContinue)) {
    throw 'Placer mise.exe approuvé dans un répertoire utilisateur et ajouter ce répertoire au PATH utilisateur. Voir docs/zero-admin.md.'
}
# L'approbation de mise.toml est volontairement manuelle. Aucune élévation.
mise install
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
mise run setup
exit $LASTEXITCODE
