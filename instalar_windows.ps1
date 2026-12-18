# =============================================================================
# PROYECTO: Digitalización Libros Patrimoniales - Colombia
# SCRIPT:   instalar_windows.ps1  ─  Instala el Buscador en Windows 10/11
# DESC:     · Instala Python y git si faltan (con winget).
#           · Crea el entorno buscador_env con las librerías de requirements.txt.
#           · Deja el acceso directo "Buscador" en el escritorio y en el menú Inicio.
#           Se puede volver a ejecutar sin problema (actualiza lo que falte).
# USO:      doble clic en instalar.bat
#           o: powershell -ExecutionPolicy Bypass -File instalar_windows.ps1
#           -SoloLibrerias: solo el entorno (lo usa Buscar actualización)
# =============================================================================

param([switch]$SoloLibrerias, [string[]]$Accesos)

$ErrorActionPreference = "Stop"
$Raiz = $PSScriptRoot
$Entorno = Join-Path $Raiz "buscador_env"
$PythonEntorno = Join-Path $Entorno "Scripts\python.exe"

function Paso($texto) { Write-Host "`n==> $texto" -ForegroundColor Cyan }
function Fallo($texto) { Write-Host "`nERROR: $texto" -ForegroundColor Red; exit 1 }

function Refrescar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
}

function Buscar-Python {
    # El "python.exe" de WindowsApps es solo un atajo a la Microsoft Store: no sirve
    $candidatos = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $candidatos += ,@("py", "-3") }
    foreach ($c in Get-Command python, python3 -All -ErrorAction SilentlyContinue) {
        if ($c.Source -notlike "*WindowsApps*") { $candidatos += ,@($c.Source) }
    }
    foreach ($d in Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*", "$env:ProgramFiles\Python3*" `
                    -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending) {
        $exe = Join-Path $d.FullName "python.exe"
        if (Test-Path $exe) { $candidatos += ,@($exe) }
    }
    foreach ($c in $candidatos) {
        $exe = $c[0]; $extra = @($c | Select-Object -Skip 1)
        try {
            $ok = & $exe @extra -c "import sys; print(sys.version_info >= (3, 9))" 2>$null
            if ($ok -eq "True") { return ,$c }
        } catch { }
    }
    return $null
}

function Instalar-Con-Winget($id, $nombre) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Fallo "Falta $nombre y este Windows no tiene winget. Instálalo a mano y vuelve a ejecutar el instalador."
    }
    Write-Host "Instalando $nombre con winget (puede pedir permiso de administrador)…"
    winget install -e --id $id --scope user --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        # Algunos paquetes no admiten --scope user
        winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements
    }
    Refrescar-Path
}

# ── 1. Python y git ─────────────────────────────────────────────────────────
if (-not $SoloLibrerias) {
    Paso "Comprobando Python"
    $Python = Buscar-Python
    if (-not $Python) {
        Instalar-Con-Winget "Python.Python.3.12" "Python 3"
        $Python = Buscar-Python
        if (-not $Python) { Fallo "No se pudo instalar Python. Instálalo desde https://www.python.org y repite." }
    }
    $exe = $Python[0]; $extra = @($Python | Select-Object -Skip 1)
    Write-Host ("Python: " + (& $exe @extra --version))

    Paso "Comprobando git (para Buscar actualización)"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Instalar-Con-Winget "Git.Git" "git"
    }
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Write-Host (git --version)
        if (-not (Test-Path (Join-Path $Raiz ".git"))) {
            Write-Host "AVISO: esta carpeta no se descargó con git clone; Buscar actualización no funcionará." `
                -ForegroundColor Yellow
        }
    } else {
        Write-Host "AVISO: git no quedó instalado; el programa funciona, pero no podrá buscar actualizaciones." `
            -ForegroundColor Yellow
    }

    # ── 2. Entorno ──────────────────────────────────────────────────────────
    if (-not (Test-Path $PythonEntorno)) {
        Paso "Creando el entorno buscador_env"
        & $exe @extra -m venv $Entorno
        if ($LASTEXITCODE -ne 0) { Fallo "No se pudo crear el entorno." }
    }
}

if (-not (Test-Path $PythonEntorno)) { Fallo "No existe buscador_env. Ejecuta instalar.bat." }

Paso "Instalando librerías (PySide6, psutil)"
& $PythonEntorno -m pip install --disable-pip-version-check -q --upgrade pip
& $PythonEntorno -m pip install --disable-pip-version-check -q -r (Join-Path $Raiz "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fallo "No se pudieron instalar las librerías (¿hay internet?)." }
& $PythonEntorno -c "import PySide6.QtWidgets, psutil"
if ($LASTEXITCODE -ne 0) { Fallo "Las librerías no cargan." }

if ($SoloLibrerias) { exit 0 }

# ── 3. Accesos directos ─────────────────────────────────────────────────────
Paso "Creando los accesos directos"
$Icono = Join-Path $Raiz "interfaz\icono.ico"
$Pythonw = Join-Path $Entorno "Scripts\pythonw.exe"
$App = Join-Path $Raiz "interfaz\app.py"
$Shell = New-Object -ComObject WScript.Shell
$Destinos = if ($Accesos) { $Accesos } else { @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) }
foreach ($carpeta in $Destinos) {
    $acceso = $Shell.CreateShortcut((Join-Path $carpeta "Buscador.lnk"))
    $acceso.TargetPath = $Pythonw
    $acceso.Arguments = "`"$App`""
    $acceso.WorkingDirectory = $Raiz
    $acceso.IconLocation = $Icono
    $acceso.Description = "Encuentra libros en la NAS o el servidor y muestra cómo llegar a ellos"
    $acceso.Save()
    Write-Host "  $carpeta\Buscador.lnk"
}

Write-Host "`nListo. Abre ""Buscador"" desde el escritorio o el menú Inicio." -ForegroundColor Green
