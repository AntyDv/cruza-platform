$ErrorActionPreference = "Stop"

Clear-Host

function Show-Title($Text) {
    Write-Host ""
    Write-Host "  ==================================================" -ForegroundColor DarkCyan
    Write-Host "   $Text" -ForegroundColor Cyan
    Write-Host "  ==================================================" -ForegroundColor DarkCyan
}

# Comprobar repositorio
git rev-parse --is-inside-work-tree *> $null

if ($LASTEXITCODE -ne 0) {
    Write-Host "No estas dentro de un repositorio Git." -ForegroundColor Red
    exit 1
}

$Root = git rev-parse --show-toplevel
$Branch = git branch --show-current
$Status = @(git status --porcelain=v1)

# Rama y sincronizacion
$Upstream = git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' 2>$null

$Ahead = 0
$Behind = 0

if ($Upstream) {
    $Counts = git rev-list --left-right --count "HEAD...$Upstream" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $Parts = $Counts -split '\s+'
        $Ahead = [int]$Parts[0]
        $Behind = [int]$Parts[1]
    }
}

# Contadores
$Staged = 0
$Modified = 0
$Untracked = 0
$Deleted = 0

foreach ($Line in $Status) {
    if ($Line.Length -lt 2) { continue }

    $X = $Line.Substring(0,1)
    $Y = $Line.Substring(1,1)

    if ($X -eq "?" -and $Y -eq "?") {
        $Untracked++
        continue
    }

    if ($X -ne " ") { $Staged++ }
    if ($Y -ne " ") { $Modified++ }
    if ($X -eq "D" -or $Y -eq "D") { $Deleted++ }
}

# Cabecera
Show-Title "CRUZA - GIT DASHBOARD"

Write-Host "  Repositorio : $Root" -ForegroundColor Gray
Write-Host "  Rama activa : $Branch" -ForegroundColor Green

# Ramas
Write-Host ""
Write-Host "  RAMAS LOCALES" -ForegroundColor Yellow

git branch -vv

# Sincronizacion
Write-Host ""
Write-Host "  SINCRONIZACION CON GITHUB" -ForegroundColor Yellow

if ($Upstream) {
    Write-Host "  Remoto : $Upstream" -ForegroundColor Gray
    Write-Host "  Adelante: $Ahead commit(s)" -ForegroundColor Green
    Write-Host "  Atras   : $Behind commit(s)" -ForegroundColor Cyan
} else {
    Write-Host "  Sin rama remota configurada." -ForegroundColor Yellow
}

# Resumen
Write-Host ""
Write-Host "  ESTADO DEL DIRECTORIO" -ForegroundColor Yellow

if ($Status.Count -eq 0) {
    Write-Host "  [OK] Directorio de trabajo limpio" -ForegroundColor Green
} else {
    Write-Host "  Archivos preparados : $Staged" -ForegroundColor Cyan
    Write-Host "  Cambios locales     : $Modified" -ForegroundColor Yellow
    Write-Host "  Archivos nuevos     : $Untracked" -ForegroundColor Green
    Write-Host "  Archivos eliminados : $Deleted" -ForegroundColor Red

    Write-Host ""
    Write-Host "  DETALLE DE ARCHIVOS" -ForegroundColor Yellow

    foreach ($Line in $Status) {
        $Code = $Line.Substring(0,2)
        $Path = $Line.Substring(3)

        $Color = "White"

        if ($Code -eq "??") {
            $Label = "NUEVO"
            $Color = "Green"
        } elseif ($Code.Contains("D")) {
            $Label = "ELIMINADO"
            $Color = "Red"
        } elseif ($Code.Contains("A")) {
            $Label = "AGREGADO"
            $Color = "Cyan"
        } else {
            $Label = "MODIFICADO"
            $Color = "Yellow"
        }

        Write-Host ("  [{0}] {1}" -f $Label,$Path) -ForegroundColor $Color
    }
}

# Historial
Show-Title "HISTORIAL VISUAL DE COMMITS"

git log --graph --decorate --oneline --all -15

# Remotos
Show-Title "REMOTOS"

git remote -v

Write-Host ""
Write-Host "  Dashboard finalizado. No se modificaron archivos." -ForegroundColor Green
Write-Host ""
