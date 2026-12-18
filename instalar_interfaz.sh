#!/usr/bin/env bash
# =============================================================================
# PROYECTO: Digitalización Libros Patrimoniales - Colombia
# SCRIPT:   instalar_interfaz.sh
# DESC:     Instala la interfaz de escritorio "Buscador":
#             · librerías de Python en buscador_env (requirements.txt)
#             · lanzador en el menú de aplicaciones y en el escritorio, con ícono
#           No usa sudo. Los paquetes del sistema los instala instalar.sh.
# USO:      bash instalar_interfaz.sh
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/buscador_env"
APP="${SCRIPT_DIR}/interfaz/app.py"
ICONO="${SCRIPT_DIR}/interfaz/icono.png"
DESKTOP_ID="buscador.desktop"
MENU_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

echo "→ Entorno de Python: ${VENV_DIR}"
[[ -d "$VENV_DIR" ]] || python3 -m venv "$VENV_DIR"
"${VENV_DIR}/bin/pip" install -q -r "${SCRIPT_DIR}/requirements.txt"

echo "→ Lanzador en el menú: ${MENU_DIR}/${DESKTOP_ID}"
mkdir -p "$MENU_DIR"
cat > "${MENU_DIR}/${DESKTOP_ID}" <<DESK
[Desktop Entry]
Type=Application
Version=1.0
Name=Buscador
Comment=Encuentra libros en la NAS o el servidor y muestra cómo llegar a ellos
Exec="${VENV_DIR}/bin/python" "${APP}"
Path=${SCRIPT_DIR}
Icon=${ICONO}
Terminal=false
Categories=Office;
StartupWMClass=buscador
DESK
chmod +x "${MENU_DIR}/${DESKTOP_ID}"
command -v update-desktop-database >/dev/null && update-desktop-database "$MENU_DIR" 2>/dev/null || true

ESCRITORIO="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
if [[ -n "$ESCRITORIO" && "$ESCRITORIO" != "$HOME" ]]; then
    mkdir -p "$ESCRITORIO"
else
    ESCRITORIO=""
    for d in "$HOME/Escritorio" "$HOME/Desktop"; do
        [[ -d "$d" ]] && { ESCRITORIO="$d"; break; }
    done
fi
if [[ -z "$ESCRITORIO" ]]; then
    echo "→ No se encontró la carpeta del escritorio; el programa queda solo en el menú."
else
    cp "${MENU_DIR}/${DESKTOP_ID}" "${ESCRITORIO}/${DESKTOP_ID}"
    chmod +x "${ESCRITORIO}/${DESKTOP_ID}"
    command -v gio >/dev/null && gio set "${ESCRITORIO}/${DESKTOP_ID}" metadata::trusted true 2>/dev/null || true
    echo "→ Acceso directo en el escritorio: ${ESCRITORIO}/${DESKTOP_ID}"
fi

echo "✅ Listo. Busca \"Buscador\" en el menú o en el escritorio."
