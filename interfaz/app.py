#!/usr/bin/env python3
# =============================================================================
# PROYECTO: Digitalización Libros Patrimoniales - Colombia
# SCRIPT:   interfaz/app.py  ─  INTERFAZ DE ESCRITORIO "Buscador" (PySide6)
# DESC:     Mismo diseño que la interfaz de PROCESAMIENTO_TM.
#             · Buscar: código o nombre del libro → dónde está, sus variaciones
#               y cómo llegar (ruta de este equipo, de red y de Windows)
#             · Configuración: ubicaciones (NAS, servidores), índice y versión
#           buscador.py hace el índice y la búsqueda; la interfaz lo usa.
# =============================================================================

import os
import socket
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSettings, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractScrollArea, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSlider, QStackedWidget, QTabBar, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))
import actualizacion as ACT  # noqa: E402
import buscador as BU        # noqa: E402

ICONO = Path(__file__).resolve().parent / "icono.png"
# Ajustes guardados (QSettings). BUSCADOR_PERFIL permite probar sin tocar los del usuario.
PERFIL = "Buscador" + os.environ.get("BUSCADOR_PERFIL", "")
VERSION = ACT.version_local()
TITULO = f"Buscador {VERSION}"
HORAS_INDICE_VIEJO = 24

LOGO_TM = Path(__file__).resolve().parent / "logo_technomart.jpg"

# Sistema visual (DESIGN.md): planos azul-negro planos, separados por aros de 1 px,
# radios de 6 px en controles y 8 px en tarjetas, sin sombras ni degradados. La
# "señal" de acento es el rojo de TechnoMart (acciones principales y estado
# activo) y el azul de marca va en foco, avance y enlaces. El modo claro es el
# mismo sistema invertido sobre planos blancos.
TEMAS = {
    "oscuro": {
        "fondo": "#020618",        # Void Canvas: lienzo, barra superior, controles oscuros
        "card": "#080e21",         # Midnight Panel: tarjetas, barra lateral, tablas
        "panel": "#0f172b",        # Deep Slate: pestaña/ítem activo, paneles internos
        "barra": "#020618",
        "borde": "#1d293d",        # Steel Outline: aros de tarjetas y separadores
        "borde_fuerte": "#314158",  # Blue Steel: aros de controles
        "texto": "#e2e8f0",        # Pale Frost
        "titulo": "#ffffff",       # Signal White
        "texto_sub": "#90a1b9",    # Muted Fog
        "acento": "#4c9fe6", "acento_suave": "#0f2340",
        "rojo": "#e1283a", "rojo_hover": "#c81d2f", "rojo_off": "#4a1d26",
        "off": "#4a5a73", "log_fondo": "#020618", "log_texto": "#e2e8f0",
        "scroll": "#314158", "hover": "#0f172b",
        "nav_fondo": "#080e21", "nav_borde": "#1d293d", "nav_texto": "#90a1b9", "nav_hover": "#0f172b",
        "nav_activo": "#0f172b", "nav_texto_activo": "#ffffff", "nav_titulo": "#5d6d87", "nav_pie": "#5d6d87",
        "nav_icono": "#90a1b9", "nav_icono_activo": "#ffffff",
        "ok": ("#062b1f", "#4ade80"), "warn": ("#2e2108", "#fbbf24"), "error": ("#33101a", "#ff8a95"),
        "gris": ("#0f172b", "#90a1b9"), "info": ("#0d2238", "#7cc0f5"),
    },
    "claro": {
        "fondo": "#f8fafc", "card": "#ffffff", "panel": "#f1f5f9", "barra": "#ffffff",
        "borde": "#e2e8f0", "borde_fuerte": "#cbd5e1",
        "texto": "#1e293b", "titulo": "#0f172b", "texto_sub": "#64748b",
        "acento": "#0c5aa6", "acento_suave": "#e8f1fb",
        "rojo": "#c01120", "rojo_hover": "#a00e1b", "rojo_off": "#ecb8bd",
        "off": "#a3b1c2", "log_fondo": "#020618", "log_texto": "#e2e8f0",
        "scroll": "#cbd5e1", "hover": "#f1f5f9",
        "nav_fondo": "#ffffff", "nav_borde": "#e2e8f0", "nav_texto": "#475569", "nav_hover": "#f1f5f9",
        "nav_activo": "#f1f5f9", "nav_texto_activo": "#0f172b", "nav_titulo": "#94a3b8", "nav_pie": "#94a3b8",
        "nav_icono": "#64748b", "nav_icono_activo": "#c01120",
        "ok": ("#e7f6ec", "#15803d"), "warn": ("#fdf3dc", "#a16207"), "error": ("#fde8ea", "#b3121f"),
        "gris": ("#f1f5f9", "#475569"), "info": ("#e8f1fb", "#0c5aa6"),
    },
}

FUENTE_TEXTO = ["Public Sans", "Inter", "Segoe UI", "Noto Sans", "DejaVu Sans", "sans-serif"]
FUENTE_TITULOS = '"Public Sans", "Inter", "Segoe UI", "DejaVu Sans", sans-serif'
# Flechas de desplegables y campos numéricos (gris del sistema, sirven en ambos temas)
FLECHA_ABAJO = (Path(__file__).resolve().parent / "flecha_abajo.svg").as_posix()
FLECHA_ARRIBA = (Path(__file__).resolve().parent / "flecha_arriba.svg").as_posix()
CHECK = (Path(__file__).resolve().parent / "check.svg").as_posix()
FUENTE_MONO = '"SFMono-Regular", "Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono", monospace'


def estilo(nombre_tema):
    """Hoja de estilos completa del tema. Los colores de estado van por propiedad
    'tipo' (pill, métricas), así un cambio de tema los repinta todos."""
    t = TEMAS[nombre_tema]
    pills = "".join(
        f'QLabel#pill[tipo="{k}"] {{ background: {t[k][0]}; color: {t[k][1]}; }}\n'
        for k in ("ok", "warn", "error", "gris", "info"))
    return f"""
QMainWindow, QScrollArea, #contenido {{ background: {t['fondo']}; }}
QWidget {{ color: {t['texto']}; font-size: 13px; }}
QToolTip {{ background: {t['card']}; color: {t['texto']}; border: 1px solid {t['borde_fuerte']};
            border-radius: 6px; padding: 6px 8px; }}

/* Barra lateral: plano contenido (como el árbol de archivos de un editor) */
QFrame#nav {{ background: {t['nav_fondo']}; border-right: 1px solid {t['nav_borde']}; }}
QFrame#logoChip {{ background: #ffffff; border-radius: 6px; }}
QLabel#navApp {{ color: {t['titulo']}; font-family: {FUENTE_TITULOS}; font-size: 15px; font-weight: 700;
                 letter-spacing: -0.3px; }}
QLabel#navAppSub {{ color: {t['nav_titulo']}; font-size: 12px; }}
QLabel#navTitulo {{ color: {t['nav_titulo']}; font-size: 10px; font-weight: 600; letter-spacing: 1.2px;
                    padding: 22px 22px 8px 22px; }}
QPushButton#navBoton {{ text-align: left; padding: 8px 10px; margin: 1px 12px; border: none;
    border-radius: 6px; background: transparent; color: {t['nav_texto']};
    font-weight: 500; font-size: 13px; }}
QPushButton#navBoton:hover {{ background: {t['nav_hover']}; color: {t['nav_texto_activo']}; border: none; }}
QPushButton#navBoton:checked {{ background: {t['nav_activo']}; color: {t['nav_texto_activo']}; font-weight: 600; }}
QFrame#navSeparador {{ background: {t['nav_borde']}; margin: 0 16px; }}
QLabel#navPie {{ color: {t['nav_pie']}; font-size: 11px; padding: 0 22px; }}

/* Barra superior de la sección: 64 px, línea de 1 px abajo */
QFrame#topbar {{ background: {t['barra']}; border-bottom: 1px solid {t['borde']}; }}
QLabel#pageTitulo {{ color: {t['titulo']}; font-family: {FUENTE_TITULOS}; font-size: 20px; font-weight: 700;
                     letter-spacing: -0.5px; }}
QLabel#pageSub {{ color: {t['texto_sub']}; font-size: 12px; }}

/* Pestañas tipo editor: la activa sobre Deep Slate, las demás transparentes */
QTabWidget#pestanas::pane {{ border: none; }}
QTabWidget#pestanas QTabBar {{ background: {t['barra']}; border-bottom: 1px solid {t['borde']}; }}
QTabWidget#pestanas QTabBar::tab {{ background: transparent; color: {t['texto_sub']}; border: none;
    border-radius: 6px; padding: 6px 12px; margin: 10px 2px 10px 2px; font-weight: 500; font-size: 13px; }}
QTabWidget#pestanas QTabBar::tab:first {{ margin-left: 24px; }}
QTabWidget#pestanas QTabBar::tab:hover {{ color: {t['texto']}; }}
QTabWidget#pestanas QTabBar::tab:selected {{ background: {t['panel']}; color: {t['titulo']};
    border: 1px solid {t['borde_fuerte']}; }}

/* Tarjetas: Midnight Panel con aro de 1 px, sin sombra */
QFrame#card {{ background: {t['card']}; border: 1px solid {t['borde']}; border-radius: 8px; }}
QFrame#lineaRoja {{ background: {t['rojo']}; border-radius: 1px; }}
QFrame#selector {{ background: {t['fondo']}; border: 1px solid {t['borde']}; border-radius: 8px; }}
QFrame#metrica {{ background: {t['fondo']}; border: 1px solid {t['borde']}; border-radius: 8px; }}
QLabel#antetitulo {{ color: {t['rojo']}; font-size: 10px; font-weight: 600; letter-spacing: 1.2px; }}
QLabel#titulo {{ color: {t['titulo']}; font-family: {FUENTE_TITULOS}; font-size: 18px; font-weight: 700;
                 letter-spacing: -0.4px; }}
QLabel#sub {{ color: {t['texto_sub']}; font-size: 12px; }}
QLabel#subtitulo {{ color: {t['titulo']}; font-weight: 600; font-size: 13px; }}
QLabel#aviso {{ color: {t['rojo']}; font-size: 12px; }}
QLabel#miniatura {{ background: #ffffff; border: 1px solid {t['borde']}; border-radius: 6px;
                    font-size: 11px; color: #64748b; }}
QLabel#pill {{ border-radius: 11px; padding: 3px 10px; font-size: 11px; font-weight: 600; }}
{pills}
QLabel#metricaValor {{ color: {t['titulo']}; font-family: {FUENTE_TITULOS}; font-size: 28px; font-weight: 700;
                       letter-spacing: -0.7px; }}
QLabel#metricaValor[tipo="error"] {{ color: {t['error'][1]}; }}
QLabel#metricaValor[tipo="warn"] {{ color: {t['warn'][1]}; }}

/* Botones: contorno oscuro por defecto; la señal roja solo en la acción principal */
QPushButton {{ padding: 6px 12px; border: 1px solid {t['borde_fuerte']}; border-radius: 6px;
               background: transparent; color: {t['texto']}; font-weight: 500; font-size: 13px; }}
QPushButton:hover {{ background: {t['hover']}; color: {t['titulo']}; border-color: {t['borde_fuerte']}; }}
QPushButton:pressed {{ background: {t['panel']}; }}
QPushButton:disabled {{ color: {t['off']}; border-color: {t['borde']}; background: transparent; }}
QPushButton#primario {{ background: {t['rojo']}; color: #ffffff; border: none; padding: 8px 16px;
                        font-size: 14px; font-weight: 600; }}
QPushButton#primario:hover {{ background: {t['rojo_hover']}; color: #ffffff; }}
QPushButton#primario:disabled {{ background: {t['rojo_off']}; color: {t['off']}; }}
QPushButton#tema {{ padding: 6px 10px; }}

/* Campos: plano oscuro con aro Blue Steel; foco en azul de marca */
QLineEdit, QSpinBox, QComboBox {{ background: {t['fondo']}; border: 1px solid {t['borde_fuerte']};
    border-radius: 6px; padding: 5px 8px; min-height: 20px; color: {t['texto']};
    selection-background-color: {t['acento']}; selection-color: #ffffff; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {t['acento']}; }}
QLineEdit[readOnly="true"] {{ background: {t['panel']}; border: 1px solid {t['borde']}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {t['off']}; background: {t['card']};
    border-color: {t['borde']}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 24px;
    border: none; background: transparent; }}
QComboBox::down-arrow {{ image: url({FLECHA_ABAJO}); width: 10px; height: 10px; }}
QSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: border; width: 20px; border: none;
    background: transparent; }}
QSpinBox::up-button {{ subcontrol-position: top right; margin-top: 3px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; margin-bottom: 3px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {t['panel']}; border-radius: 4px; }}
QSpinBox::up-arrow {{ image: url({FLECHA_ARRIBA}); width: 9px; height: 9px; }}
QSpinBox::down-arrow {{ image: url({FLECHA_ABAJO}); width: 9px; height: 9px; }}
QComboBox {{ combobox-popup: 0; }}
QComboBox QAbstractItemView {{ background: {t['card']}; border: 1px solid {t['borde_fuerte']};
    selection-background-color: {t['panel']}; selection-color: {t['titulo']}; outline: none; }}

/* Casillas: aro Blue Steel; marcadas, en rojo de marca con ✓ blanca */
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator, QTableWidget::indicator {{ width: 14px; height: 14px; border-radius: 4px;
    border: 1px solid {t['borde_fuerte']}; background: {t['fondo']}; }}
QCheckBox::indicator:hover, QTableWidget::indicator:hover {{ border-color: {t['acento']}; }}
QCheckBox::indicator:checked, QTableWidget::indicator:checked {{ background: {t['rojo']}; border-color: {t['rojo']};
    image: url({CHECK}); }}
QCheckBox::indicator:disabled, QTableWidget::indicator:disabled {{ background: {t['card']}; border-color: {t['borde']}; }}
/* Opciones (una de varias): mismo aro que las casillas, redondo; la elegida, en rojo */
QRadioButton {{ spacing: 8px; color: {t['texto']}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px;
    border: 1px solid {t['borde_fuerte']}; background: {t['fondo']}; }}
QRadioButton::indicator:hover {{ border-color: {t['acento']}; }}
QRadioButton::indicator:checked {{ border: 4px solid {t['rojo']}; background: {t['titulo']}; width: 8px; height: 8px; }}

/* Barras de avance y deslizador */
QProgressBar {{ border: none; background: {t['borde']}; border-radius: 3px; }}
QProgressBar::chunk {{ background: {t['acento']}; border-radius: 3px; }}
QSlider::groove:horizontal {{ height: 4px; background: {t['borde']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t['acento']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    background: {t['titulo']}; border: 2px solid {t['acento']}; }}

/* Tablas: plano contenido con aro de 1 px */
QTableWidget {{ background: {t['card']}; alternate-background-color: {t['fondo']}; border: 1px solid {t['borde']};
    border-radius: 8px; gridline-color: transparent; }}
QTableWidget::item {{ padding: 0 6px; border-bottom: 1px solid {t['borde']}; }}
QTableWidget::item:disabled {{ color: {t['off']}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {t['card']}; border: none; border-bottom: 1px solid {t['borde']};
    padding: 8px 6px; color: {t['texto_sub']}; font-weight: 600; font-size: 12px; }}
QTableCornerButton::section {{ background: {t['card']}; border: none; }}

/* Log: como un fragmento de terminal */
QPlainTextEdit {{ background: {t['log_fondo']}; color: {t['log_texto']}; border: 1px solid {t['borde']};
    border-radius: 6px; font-family: {FUENTE_MONO}; font-size: 12px; padding: 8px 12px; }}

/* Barras de desplazamiento finas */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['scroll']}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['scroll']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; height: 0; width: 0; }}
QMessageBox, QFileDialog {{ background: {t['card']}; color: {t['texto']}; }}
"""


def paleta(nombre_tema):
    """Paleta de Qt del tema: con ella Fusion dibuja casillas, flechas y diálogos
    con los colores correctos (la hoja de estilos no los cubre)."""
    t = TEMAS[nombre_tema]
    p = QPalette()
    for rol, color in [
        (QPalette.Window, t["fondo"]), (QPalette.WindowText, t["texto"]),
        (QPalette.Base, t["card"]), (QPalette.AlternateBase, t["panel"]),
        (QPalette.Text, t["texto"]), (QPalette.Button, t["card"]),
        (QPalette.ButtonText, t["texto"]), (QPalette.Highlight, t["acento"]),
        (QPalette.HighlightedText, "#ffffff"),
        (QPalette.ToolTipBase, t["card"]), (QPalette.ToolTipText, t["texto"]),
        (QPalette.PlaceholderText, t["texto_sub"]), (QPalette.Link, t["acento"]),
    ]:
        p.setColor(rol, QColor(color))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor(t["off"]))
    p.setColor(QPalette.Disabled, QPalette.WindowText, QColor(t["off"]))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(t["off"]))
    return p


ICONOS_NAV = {
    "procesar": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M3 13h18"/>',
    "metadatos": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.4"/>',
    "contenedor": '<path d="M3 4h18v4H3z"/><path d="M5 8h14v12H5z"/><path d="M10 12h4"/>',
    "registro": '<path d="M5 3h14v18H5z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    "configuracion": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3'
                     'M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
}


def icono_nav(nombre, tema="oscuro"):
    """Ícono de trazo: gris en reposo; en la sección activa, blanco (oscuro) o rojo (claro)."""
    t = TEMAS[tema]
    icono = QIcon()
    for color, estado in ((t["nav_icono"], QIcon.Off), (t["nav_icono_activo"], QIcon.On)):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" '
               f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
               f'stroke-linejoin="round">{ICONOS_NAV[nombre]}</svg>')
        pix = QPixmap()
        pix.loadFromData(svg.encode(), "SVG")
        icono.addPixmap(pix, QIcon.Normal, estado)
    return icono


def pill(texto, tipo):
    lbl = QLabel(texto, objectName="pill")
    lbl.setProperty("tipo", tipo)
    lbl.setAlignment(Qt.AlignCenter)
    return lbl


def tipo_pill(lbl, texto, tipo):
    """Cambia texto y color de una pill ya creada (el color lo pone la hoja de estilos)."""
    lbl.setText(texto)
    lbl.setProperty("tipo", tipo)
    lbl.style().unpolish(lbl)
    lbl.style().polish(lbl)


ICONOS_NAV["buscar"] = '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>'

COINCIDENCIA = {"exacto": ("Exacto", "ok"), "variacion": ("Variación", "info"), "parecido": ("Parecido", "warn")}


def hace(iso):
    """'hace 3 h', 'hace 2 días'… desde una fecha ISO."""
    if not iso:
        return "nunca"
    try:
        seg = (datetime.now() - datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return iso
    if seg < 90:
        return "hace un momento"
    if seg < 3600:
        return f"hace {seg / 60:.0f} min"
    if seg < 86400 * 2:
        return f"hace {seg / 3600:.0f} h"
    return f"hace {seg / 86400:.0f} días"


def mostrar_en_carpeta(ruta):
    """Abre la carpeta que contiene `ruta` con el libro ya seleccionado. False si no se pudo."""
    try:
        if BU.WINDOWS:
            subprocess.Popen(f'explorer /select,"{ruta}"')
            return True
        uri = QUrl.fromLocalFile(str(ruta)).toString(QUrl.FullyEncoded)
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.FileManager1",
                            "--object-path", "/org/freedesktop/FileManager1",
                            "--method", "org.freedesktop.FileManager1.ShowItems", f"['{uri}']", ""],
                           capture_output=True, timeout=5)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def miles(n):
    return f"{n or 0:,}".replace(",", ".")


class SinRueda(QObject):
    """La rueda del ratón nunca cambia una selección (listas, números, deslizadores,
    pestañas): sobre ellos solo desplaza la página, como si no estuvieran ahí."""

    TIPOS = (QComboBox, QAbstractSpinBox, QSlider, QTabBar)

    def eventFilter(self, obj, evento):
        if evento.type() == QEvent.Wheel and isinstance(obj, self.TIPOS):
            w = obj.parentWidget()
            while w is not None and not isinstance(w, QAbstractScrollArea):
                w = w.parentWidget()
            if w is not None:
                QApplication.sendEvent(w.viewport(), evento)
            return True
        return False


class Ventana(QMainWindow):
    actualizacion_lista = Signal(str, object)  # paso ('buscar' | 'instalar'), resultado o ErrorActualizacion
    indice_avance = Signal(str, int, str)       # ubicación, carpetas recorridas, carpeta actual
    indice_fin = Signal(object)                 # [(ubicación, entradas o mensaje de error)], o None si se detuvo

    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITULO)
        self.setWindowIcon(QIcon(str(ICONO)))
        self.resize(1320, 940)
        self.ajustes = QSettings("TechnoMart", PERFIL)
        self.tema = "claro"
        self.con = BU.conectar()
        self.indexando = None          # threading.Event para detener, mientras se indexa
        self.resultados = []
        self.version_nueva = None

        raiz = QWidget(objectName="contenido")
        cuerpo = QHBoxLayout(raiz)
        cuerpo.setContentsMargins(0, 0, 0, 0)
        cuerpo.setSpacing(0)
        cuerpo.addWidget(self._barra_lateral())
        derecha = QVBoxLayout()
        derecha.setContentsMargins(0, 0, 0, 0)
        derecha.setSpacing(0)
        derecha.addWidget(self._barra_superior())
        self.secciones = QStackedWidget()
        derecha.addWidget(self.secciones, 1)
        cuerpo.addLayout(derecha, 1)
        self.setCentralWidget(raiz)

        # ── Sección BUSCAR ──
        self.col = self._pagina("BUSCAR", "buscar", "Encuentra un libro en la NAS o el servidor, sus "
                                                    "variaciones y cómo llegar a él")
        self._seccion_buscar()
        self._seccion_resultados()
        self._seccion_llegar()
        self.col.addStretch()

        # ── Sección CONFIGURACIÓN: al pie de la barra, aparte de las de trabajo ──
        self.nav_lay.addStretch()
        separador = QFrame(objectName="navSeparador")
        separador.setFixedHeight(1)
        self.nav_lay.addWidget(separador)
        self.nav_lay.addSpacing(8)
        self.col = self._pagina("CONFIGURACIÓN", "configuracion", "Dónde buscar, índice y versión del programa")
        self._seccion_ubicaciones()
        self._seccion_version()
        self.col.addStretch()
        self.nav_lay.addSpacing(10)
        self.nav_pie = QLabel(f"v{VERSION}\n{socket.gethostname()}", objectName="navPie")
        self.nav_lay.addWidget(self.nav_pie)

        self.actualizacion_lista.connect(self._actualizacion_lista)
        self.indice_avance.connect(self._indice_avance)
        self.indice_fin.connect(self._indice_fin)
        for combo in self.findChildren(QComboBox):
            combo.activated.connect(combo.hidePopup)
        self._ir_a(int(self.ajustes.value("seccion", 0)))

        self.aplicar_tema(self.ajustes.value("tema", "oscuro"))
        self._pintar_ubicaciones()
        if self.auto_indice.isChecked() and self._indice_viejo():
            self.actualizar_indice()

    # ── Construcción ────────────────────────────────────────────────────────

    @staticmethod
    def _desplazable():
        """Área desplazable para apilar tarjetas: (widget, layout)."""
        cont = QWidget(objectName="contenido")
        col = QVBoxLayout(cont)
        col.setContentsMargins(22, 18, 22, 22)
        col.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(cont)
        return scroll, col

    def _pagina(self, nombre, icono, descripcion):
        scroll, col = self._desplazable()
        self._seccion_nav(nombre, scroll, icono, descripcion)
        return col

    def _seccion_nav(self, nombre, widget, icono, descripcion):
        indice = self.secciones.addWidget(widget)
        titulo = nombre.capitalize()
        b = QPushButton(f"  {titulo}", objectName="navBoton")
        b.setIcon(icono_nav(icono, self.tema))
        b.setProperty("icono", icono)
        b.setIconSize(QSize(18, 18))
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False, i=indice: self._ir_a(i))
        self.nav_lay.addWidget(b)
        self.botones_nav.append((b, titulo, descripcion))

    def _ir_a(self, indice):
        indice = indice if 0 <= indice < self.secciones.count() else 0
        self.secciones.setCurrentIndex(indice)
        for i, (b, titulo, descripcion) in enumerate(self.botones_nav):
            b.setChecked(i == indice)
            if i == indice:
                self.page_titulo.setText(titulo)
                self.page_sub.setText(descripcion)
        self.ajustes.setValue("seccion", indice)

    def _card(self, paso, titulo):
        """Tarjeta con el encabezado de la web: línea roja + antetítulo + título."""
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 18)
        lay.setSpacing(10)
        fila = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(2)
        ante = QHBoxLayout()
        ante.setSpacing(8)
        linea = QFrame(objectName="lineaRoja")
        linea.setFixedSize(22, 3)
        ante.addWidget(linea, 0, Qt.AlignVCenter)
        ante.addWidget(QLabel(f"PASO {paso}" if isinstance(paso, int) else paso, objectName="antetitulo"))
        ante.addStretch()
        textos.addLayout(ante)
        textos.addWidget(QLabel(titulo, objectName="titulo"))
        fila.addLayout(textos)
        fila.addStretch()
        lay.addLayout(fila)
        self.col.addWidget(card)
        return lay, fila

    def _barra_lateral(self):
        nav = QFrame(objectName="nav")
        nav.setFixedWidth(272)
        self.nav_lay = QVBoxLayout(nav)
        self.nav_lay.setContentsMargins(0, 18, 0, 16)
        self.nav_lay.setSpacing(0)
        marca = QHBoxLayout()
        marca.setContentsMargins(18, 0, 18, 0)
        chip = QFrame(objectName="logoChip")
        hc = QHBoxLayout(chip)
        hc.setContentsMargins(10, 6, 10, 6)
        logo = QLabel()
        pix = QPixmap(str(LOGO_TM))
        if not pix.isNull():
            logo.setPixmap(pix.scaledToHeight(40, Qt.SmoothTransformation))
        hc.addWidget(logo)
        marca.addWidget(chip)
        marca.addStretch()
        self.nav_lay.addLayout(marca)
        textos = QVBoxLayout()
        textos.setContentsMargins(22, 12, 18, 0)
        textos.setSpacing(1)
        textos.addWidget(QLabel("Buscador", objectName="navApp"))
        textos.addWidget(QLabel("Libros en la NAS y el servidor", objectName="navAppSub"))
        self.nav_lay.addLayout(textos)
        self.nav_lay.addWidget(QLabel("SECCIONES", objectName="navTitulo"))
        self.botones_nav = []
        return nav

    def _barra_superior(self):
        barra = QFrame(objectName="topbar")
        barra.setFixedHeight(64)
        fila = QHBoxLayout(barra)
        fila.setContentsMargins(24, 8, 20, 8)
        fila.setSpacing(14)
        textos = QVBoxLayout()
        textos.setSpacing(1)
        self.page_titulo = QLabel(objectName="pageTitulo")
        self.page_sub = QLabel(objectName="pageSub")
        textos.addWidget(self.page_titulo)
        textos.addWidget(self.page_sub)
        fila.addLayout(textos, 1)
        self.estado_general = pill("Índice listo", "ok")
        fila.addWidget(self.estado_general, 0, Qt.AlignVCenter)
        self.btn_tema = QPushButton(objectName="tema")
        self.btn_tema.setCursor(Qt.PointingHandCursor)
        self.btn_tema.setMinimumWidth(140)
        self.btn_tema.clicked.connect(self.cambiar_tema)
        fila.addWidget(self.btn_tema, 0, Qt.AlignVCenter)
        return barra

    # ── PASO 1 · Buscar ─────────────────────────────────────────────────────

    def _seccion_buscar(self):
        lay, _ = self._card(1, "Buscar un libro")
        fila = QHBoxLayout()
        self.texto = QLineEdit()
        self.texto.setPlaceholderText("Código o nombre del libro, p. ej. AR10585")
        self.texto.setClearButtonEnabled(True)
        self.texto.setMinimumHeight(30)
        self.texto.returnPressed.connect(self.buscar)
        fila.addWidget(self.texto, 1)
        self.btn_buscar = QPushButton("Buscar", objectName="primario")
        self.btn_buscar.clicked.connect(self.buscar)
        fila.addWidget(self.btn_buscar)
        lay.addLayout(fila)

        opciones = QHBoxLayout()
        self.parecidos = QCheckBox("Incluir parecidos (posibles errores de escritura)")
        self.parecidos.setToolTip("También muestra nombres casi iguales: una letra o número de más, de menos o "
                                  "cambiado,\np. ej. AR1585 o ps190 en vez de ps19. Los libros vecinos de la serie "
                                  "(AR10586) no se muestran.")
        self.parecidos.setChecked(self.ajustes.value("parecidos", "true") == "true")
        self.parecidos.toggled.connect(lambda v: self.ajustes.setValue("parecidos", "true" if v else "false"))
        self.parecidos.toggled.connect(lambda _: self.texto.text().strip() and self.buscar())
        opciones.addWidget(self.parecidos)
        opciones.addStretch()
        lay.addLayout(opciones)

        # Estado del índice: se busca en él, así que debe estar al día
        bloque = QFrame(objectName="selector")
        v = QVBoxLayout(bloque)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(6)
        cab = QHBoxLayout()
        cab.addWidget(QLabel("Índice", objectName="subtitulo"))
        self.estado_indice = QLabel(objectName="sub")
        self.estado_indice.setWordWrap(True)
        cab.addWidget(self.estado_indice, 1)
        self.btn_indexar = QPushButton("↻  Actualizar índice")
        self.btn_indexar.setToolTip("Vuelve a recorrer las ubicaciones para encontrar lo nuevo y lo que se movió")
        self.btn_indexar.clicked.connect(self.actualizar_indice)
        cab.addWidget(self.btn_indexar)
        self.btn_detener = QPushButton("■  Detener")
        self.btn_detener.clicked.connect(self.detener_indice)
        self.btn_detener.hide()
        cab.addWidget(self.btn_detener)
        v.addLayout(cab)
        self.barra_indice = QProgressBar(maximum=0, textVisible=False)
        self.barra_indice.setFixedHeight(8)
        self.barra_indice.hide()
        v.addWidget(self.barra_indice)
        self.detalle_indice = QLabel(objectName="sub")
        self.detalle_indice.hide()
        v.addWidget(self.detalle_indice)
        lay.addWidget(bloque)

    # ── PASO 2 · Resultados ─────────────────────────────────────────────────

    def _seccion_resultados(self):
        lay, fila = self._card(2, "Dónde está")
        metricas = QHBoxLayout()
        self.metrica = {}
        for clave, titulo, tipo in [("exacto", "Exactos", ""), ("variacion", "Variaciones", ""),
                                    ("parecido", "Parecidos", "warn")]:
            caja = QFrame(objectName="metrica")
            v = QVBoxLayout(caja)
            v.setContentsMargins(12, 8, 12, 8)
            v.addWidget(QLabel(titulo, objectName="sub"))
            valor = QLabel("0", objectName="metricaValor")
            valor.setProperty("tipo", tipo)
            v.addWidget(valor)
            metricas.addWidget(caja)
            self.metrica[clave] = valor
        lay.addLayout(metricas)
        self.resumen = QLabel("Escribe el código del libro y pulsa Buscar.", objectName="sub")
        self.resumen.setWordWrap(True)
        lay.addWidget(self.resumen)

        self.tabla = QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(["Coincidencia", "Nombre", "Qué es", "Ubicación", "Carpeta donde está"])
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setSelectionMode(QTableWidget.SingleSelection)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        self.tabla.setColumnWidth(0, 120)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.Stretch)
        self.tabla.verticalHeader().setDefaultSectionSize(34)
        self.tabla.setMinimumHeight(360)
        self.tabla.itemSelectionChanged.connect(self._mostrar_detalle)
        self.tabla.cellDoubleClicked.connect(lambda *_: self._abrir_resultado(contenedora=False))
        lay.addWidget(self.tabla)

    # ── PASO 3 · Cómo llegar ────────────────────────────────────────────────

    def _seccion_llegar(self):
        lay, fila = self._card(3, "Cómo llegar")
        self.llegar_vacio = QLabel("Elige un resultado de la lista.", objectName="sub")
        lay.addWidget(self.llegar_vacio)
        self.llegar = QWidget()
        v = QVBoxLayout(self.llegar)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        cab = QHBoxLayout()
        self.llegar_nombre = QLabel(objectName="subtitulo")
        cab.addWidget(self.llegar_nombre)
        self.llegar_existe = pill("", "ok")
        cab.addWidget(self.llegar_existe)
        cab.addStretch()
        v.addLayout(cab)
        self.llegar_camino = QLabel(objectName="sub")
        self.llegar_camino.setWordWrap(True)
        self.llegar_camino.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.llegar_camino)

        bloque = QFrame(objectName="selector")
        gc = QGridLayout(bloque)
        gc.setContentsMargins(14, 10, 14, 12)
        gc.setHorizontalSpacing(10)
        gc.setVerticalSpacing(6)
        self.campo_ruta = {}
        for fila_g, (clave, nombre, ayuda) in enumerate([
                ("local", "En este equipo", "Ruta para abrirla aquí, en Archivos o en la terminal"),
                ("red", "En la red", "Dirección para pegar en Archivos › Conectar al servidor"),
                ("windows", "En Windows", "Ruta para pegar en el Explorador de archivos de un equipo Windows")]):
            etiqueta = QLabel(nombre)
            etiqueta.setStyleSheet("font-weight:700;")
            etiqueta.setToolTip(ayuda)
            etiqueta.setMinimumWidth(110)
            gc.addWidget(etiqueta, fila_g, 0)
            campo = QLineEdit(readOnly=True)
            campo.setToolTip(ayuda)
            gc.addWidget(campo, fila_g, 1)
            b = QPushButton("Copiar")
            b.clicked.connect(lambda _=False, c=campo: self._copiar(c.text()))
            gc.addWidget(b, fila_g, 2)
            self.campo_ruta[clave] = (etiqueta, campo, b)
        gc.setColumnStretch(1, 1)
        v.addWidget(bloque)

        botones = QHBoxLayout()
        self.btn_abrir = QPushButton("Abrir", objectName="primario")
        self.btn_abrir.clicked.connect(lambda: self._abrir_resultado(contenedora=False))
        botones.addWidget(self.btn_abrir)
        self.btn_contenedora = QPushButton("Abrir la carpeta donde está")
        self.btn_contenedora.clicked.connect(lambda: self._abrir_resultado(contenedora=True))
        botones.addWidget(self.btn_contenedora)
        self.aviso_llegar = QLabel(objectName="aviso")
        botones.addWidget(self.aviso_llegar, 1)
        v.addLayout(botones)
        self.llegar.hide()
        lay.addWidget(self.llegar)

    # ── Búsqueda ────────────────────────────────────────────────────────────

    def buscar(self):
        texto = self.texto.text().strip()
        if len(BU.clave(texto)) < 2:
            self.resumen.setText("Escribe al menos dos letras o números del código del libro.")
            return
        if not BU.ubicaciones(self.con):
            self.resumen.setText("Aún no hay ubicaciones. Agrega la NAS o el servidor en Configuración.")
            return
        self.resultados = BU.buscar(self.con, texto, parecidos=self.parecidos.isChecked())
        self.tabla.setRowCount(0)
        cuenta = {"exacto": 0, "variacion": 0, "parecido": 0}
        raices = {u["nombre"]: u["ruta"] for u in BU.ubicaciones(self.con)}
        for d in self.resultados:
            cuenta[d["coincidencia"]] += 1
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)
            texto_p, tipo_p = COINCIDENCIA[d["coincidencia"]]
            celda = QWidget()
            hc = QHBoxLayout(celda)
            hc.setContentsMargins(6, 4, 6, 4)
            hc.addWidget(pill(texto_p, tipo_p))
            hc.addStretch()
            self.tabla.setItem(fila, 0, QTableWidgetItem(""))
            self.tabla.setCellWidget(fila, 0, celda)
            nombre = QTableWidgetItem(d["nombre"])
            self.tabla.setItem(fila, 1, nombre)
            self.tabla.setItem(fila, 2, QTableWidgetItem(BU.describir(d)))
            self.tabla.setItem(fila, 3, QTableWidgetItem(d["ubicacion"]))
            padre = str(Path(d["ruta"]).parent)
            raiz = raices.get(d["ubicacion"], "")
            relativa = padre[len(raiz):].lstrip("/\\") if raiz and padre.startswith(raiz) else padre
            item = QTableWidgetItem(relativa or "(en la raíz de la ubicación)")
            item.setToolTip(padre)
            self.tabla.setItem(fila, 4, item)
        for clave, valor in self.metrica.items():
            valor.setText(str(cuenta[clave]))
        if not self.resultados:
            self.resumen.setText(f"No se encontró «{texto}». Revisa el código, marca «Incluir parecidos» o "
                                 "actualiza el índice si el libro es reciente.")
        else:
            exactos = cuenta["exacto"]
            otros = cuenta["variacion"] + cuenta["parecido"]
            self.resumen.setText(
                (f"«{texto}» está en {exactos} lugar(es)" if exactos else f"No hay nada llamado exactamente «{texto}»")
                + (f"; además hay {otros} variación(es) o parecido(s)." if otros else ".")
                + "  Elige uno para ver cómo llegar.")
            self.tabla.selectRow(0)
        self._mostrar_detalle()

    def _actual(self):
        filas = self.tabla.selectionModel().selectedRows() if self.tabla.selectionModel() else []
        if not filas or filas[0].row() >= len(self.resultados):
            return None
        return self.resultados[filas[0].row()]

    def _mostrar_detalle(self):
        d = self._actual()
        self.llegar.setVisible(d is not None)
        self.llegar_vacio.setVisible(d is None)
        if d is None:
            return
        u = {x["nombre"]: x["ruta"] for x in BU.ubicaciones(self.con)}
        self.llegar_nombre.setText(d["nombre"])
        self.llegar_camino.setText("  ›  ".join(BU.camino(d["ruta"], u.get(d["ubicacion"], ""), d["ubicacion"])))
        existe = Path(d["ruta"]).exists()
        tipo_pill(self.llegar_existe, "Está ahí" if existe else "Ya no está en esa ruta", "ok" if existe else "error")
        self.aviso_llegar.setText("" if existe else "Se movió o se borró después de indexar: actualiza el índice.")
        rutas = BU.rutas_de(d["ruta"])
        if rutas.get("windows") == rutas["local"]:
            del rutas["windows"]     # en Windows la ruta de este equipo ya es la de Windows
        for clave, (etiqueta, campo, boton) in self.campo_ruta.items():
            valor = rutas.get(clave, "")
            campo.setText(valor)
            for w in (etiqueta, campo, boton):
                w.setVisible(bool(valor))
        self.btn_abrir.setText("Abrir la carpeta" if d["carpeta"] else "Abrir el archivo")

    def _abrir_resultado(self, contenedora):
        d = self._actual()
        if not d:
            return
        ruta = Path(d["ruta"])
        destino = ruta.parent if contenedora else ruta
        if not destino.exists():
            self.aviso_llegar.setText(f"No se puede abrir: {destino} no existe (¿NAS desconectada?).")
            return
        if contenedora and mostrar_en_carpeta(ruta):
            return
        if BU.WINDOWS:
            os.startfile(str(destino))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(destino)))

    def _copiar(self, texto):
        if texto:
            QApplication.clipboard().setText(texto)
            self.statusBar().showMessage("Copiado: " + texto, 4000)

    # ── Índice ──────────────────────────────────────────────────────────────

    def _indice_viejo(self):
        us = BU.ubicaciones(self.con)
        if not us:
            return False
        for u in us:
            if not u["indexado"]:
                return True
            try:
                if (datetime.now() - datetime.fromisoformat(u["indexado"])).total_seconds() > HORAS_INDICE_VIEJO * 3600:
                    return True
            except ValueError:
                return True
        return False

    def _pintar_indice(self):
        us = BU.ubicaciones(self.con)
        if self.indexando:
            tipo_pill(self.estado_general, "Actualizando índice…", "info")
        elif not us:
            tipo_pill(self.estado_general, "Sin ubicaciones", "warn")
        elif any(u["error"] for u in us) or any(not u["indexado"] for u in us):
            tipo_pill(self.estado_general, "Índice incompleto", "warn")
        else:
            tipo_pill(self.estado_general, "Índice listo", "ok")
        if not us:
            self.estado_indice.setText("No hay ubicaciones. Agrega la NAS o el servidor en Configuración.")
            return
        total = sum(u["entradas"] or 0 for u in us)
        fechas = [u["indexado"] for u in us if u["indexado"]]
        texto = f"{len(us)} ubicación(es) · {miles(total)} carpetas y archivos"
        texto += f" · actualizado {hace(min(fechas))}" if fechas else " · sin indexar"
        errores = [u["nombre"] for u in us if u["error"]]
        if errores:
            texto += f" · sin acceso: {', '.join(errores)}"
        self.estado_indice.setText(texto)

    def actualizar_indice(self):
        if self.indexando:
            return
        nombres = [u["nombre"] for u in BU.ubicaciones(self.con)]
        if not nombres:
            QMessageBox.information(self, TITULO, "Primero agrega una ubicación en Configuración.")
            return
        parar = threading.Event()
        self.indexando = parar
        self.btn_indexar.hide()
        self.btn_detener.show()
        self.btn_detener.setEnabled(True)
        self.barra_indice.show()
        self.detalle_indice.show()
        self.detalle_indice.setText("Empezando…")
        self._pintar_indice()
        for w in self.botones_ubic:
            w.setEnabled(False)

        def correr():
            con = BU.conectar()
            resultado = []
            try:
                for n in nombres:
                    try:
                        total = BU.indexar(con, n, lambda c, r, n=n: self.indice_avance.emit(n, c, r), parar.is_set)
                        resultado.append((n, total))
                    except BU.Cancelado:
                        resultado = None
                        break
                    except (OSError, ValueError) as e:
                        resultado.append((n, str(e)))
            finally:
                con.close()
            self.indice_fin.emit(resultado)
        threading.Thread(target=correr, daemon=True).start()

    def detener_indice(self):
        if self.indexando:
            self.indexando.set()
            self.btn_detener.setEnabled(False)
            self.detalle_indice.setText("Deteniendo… el índice anterior se conserva.")

    def _indice_avance(self, nombre, carpetas, ruta):
        if self.indexando and not self.indexando.is_set():
            self.detalle_indice.setText(f"{nombre}: {miles(carpetas)} carpetas recorridas · {ruta}")

    def _indice_fin(self, resultado):
        self.indexando = None
        self.btn_detener.hide()
        self.btn_indexar.show()
        self.barra_indice.hide()
        for w in self.botones_ubic:
            w.setEnabled(True)
        if resultado is None:
            self.detalle_indice.setText("Detenido. Se sigue usando el índice anterior.")
        else:
            partes = [f"{n}: {miles(r)} entradas" if isinstance(r, int) else f"{n}: ✗ {r}" for n, r in resultado]
            self.detalle_indice.setText("Índice actualizado. " + " · ".join(partes))
        self._pintar_ubicaciones()
        if self.texto.text().strip():
            self.buscar()

    # ── Configuración: ubicaciones ──────────────────────────────────────────

    def _seccion_ubicaciones(self):
        lay, fila = self._card("UBICACIONES", "Dónde buscar")
        como = ("escribe \\\\servidor\\recurso en la barra del Explorador de archivos (o conéctala como unidad "
                "de red, p. ej. Z:)" if BU.WINDOWS else
                "conéctala primero en Archivos › Otras ubicaciones (smb://servidor/recurso)")
        nota = QLabel(f"Agrega cada NAS, servidor o disco donde hay libros. Para una NAS: {como} y después elige "
                      "aquí su carpeta. El índice se guarda en este equipo; actualízalo cuando haya libros nuevos "
                      "o movidos.", objectName="sub")
        nota.setWordWrap(True)
        lay.addWidget(nota)
        cab = QHBoxLayout()
        cab.addStretch()
        b_agregar = QPushButton("+  Agregar ubicación…")
        b_agregar.clicked.connect(self.agregar_ubicacion)
        cab.addWidget(b_agregar)
        b_quitar = QPushButton("Quitar")
        b_quitar.clicked.connect(self.quitar_ubicacion)
        cab.addWidget(b_quitar)
        b_indexar = QPushButton("↻  Actualizar índice")
        b_indexar.clicked.connect(self.actualizar_indice)
        cab.addWidget(b_indexar)
        self.botones_ubic = [b_agregar, b_quitar, b_indexar]
        lay.addLayout(cab)
        self.tabla_ubic = QTableWidget(0, 4)
        self.tabla_ubic.setHorizontalHeaderLabels(["Nombre", "Carpeta", "Índice", "Estado"])
        self.tabla_ubic.verticalHeader().setVisible(False)
        self.tabla_ubic.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla_ubic.setSelectionMode(QTableWidget.SingleSelection)
        self.tabla_ubic.setEditTriggers(QTableWidget.NoEditTriggers)
        h = self.tabla_ubic.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.Fixed)
        self.tabla_ubic.setColumnWidth(3, 200)
        self.tabla_ubic.verticalHeader().setDefaultSectionSize(34)
        self.tabla_ubic.setMinimumHeight(180)
        lay.addWidget(self.tabla_ubic)
        self.auto_indice = QCheckBox(f"Actualizar el índice al abrir el programa si tiene más de {HORAS_INDICE_VIEJO} h")
        self.auto_indice.setChecked(self.ajustes.value("auto_indice", "true") == "true")
        self.auto_indice.toggled.connect(lambda v: self.ajustes.setValue("auto_indice", "true" if v else "false"))
        lay.addWidget(self.auto_indice)

    def _pintar_ubicaciones(self):
        us = BU.ubicaciones(self.con)
        self.tabla_ubic.setRowCount(0)
        for u in us:
            f = self.tabla_ubic.rowCount()
            self.tabla_ubic.insertRow(f)
            self.tabla_ubic.setItem(f, 0, QTableWidgetItem(u["nombre"]))
            ruta = QTableWidgetItem(u["ruta"])
            ruta.setToolTip(u["ruta"])
            self.tabla_ubic.setItem(f, 1, ruta)
            self.tabla_ubic.setItem(f, 2, QTableWidgetItem(
                f"{miles(u['entradas'])} entradas · {hace(u['indexado'])}" if u["indexado"] else "Sin indexar"))
            if u["error"]:
                estado = pill("Sin acceso", "error")
                estado.setToolTip(u["error"])
            elif not u["indexado"]:
                estado = pill("Falta indexar", "warn")
            elif not Path(u["ruta"]).is_dir():
                estado = pill("Desconectada", "error")
            else:
                estado = pill("Conectada", "ok")
            celda = QWidget()
            hc = QHBoxLayout(celda)
            hc.setContentsMargins(6, 4, 6, 4)
            hc.addWidget(estado)
            hc.addStretch()
            self.tabla_ubic.setCellWidget(f, 3, celda)
        self._pintar_indice()

    def agregar_ubicacion(self):
        ruta = QFileDialog.getExistingDirectory(self, "Carpeta de la NAS o del servidor",
                                                self.ajustes.value("ultima_ubicacion", "") or str(Path.home()))
        if not ruta:
            return
        self.ajustes.setValue("ultima_ubicacion", ruta)
        nombre, ok = QInputDialog.getText(self, "Agregar ubicación", "Nombre para reconocerla (p. ej. NAS Funza):",
                                          text=Path(ruta).name or ruta)
        if not ok:
            return
        try:
            BU.agregar_ubicacion(self.con, nombre, ruta)
        except ValueError as e:
            QMessageBox.warning(self, TITULO, str(e))
            return
        self._pintar_ubicaciones()
        if QMessageBox.question(self, TITULO, f"¿Indexar «{nombre.strip()}» ahora? En una NAS grande puede tardar "
                                "varios minutos; mientras tanto se puede seguir buscando.") == QMessageBox.Yes:
            self.actualizar_indice()

    def quitar_ubicacion(self):
        filas = self.tabla_ubic.selectionModel().selectedRows()
        if not filas:
            QMessageBox.information(self, TITULO, "Elige en la tabla la ubicación que quieres quitar.")
            return
        nombre = self.tabla_ubic.item(filas[0].row(), 0).text()
        if QMessageBox.question(self, TITULO, f"¿Quitar «{nombre}» y su índice? No se borra nada de la NAS; solo "
                                "se deja de buscar ahí.") != QMessageBox.Yes:
            return
        BU.quitar_ubicacion(self.con, nombre)
        self._pintar_ubicaciones()

    # ── Versión y actualización ──

    def _seccion_version(self):
        lay, _ = self._card("CONFIGURACIÓN", "Versión del programa")
        nota = QLabel("Busca en GitHub si hay una versión más nueva y la instala. Los ajustes, las ubicaciones y el "
                      "índice se conservan.", objectName="sub")
        nota.setWordWrap(True)
        lay.addWidget(nota)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Instalada", objectName="subtitulo"))
        fila.addWidget(QLabel(f"v{VERSION}"))
        fila.addSpacing(16)
        self.btn_buscar_act = QPushButton("Buscar actualización")
        self.btn_buscar_act.clicked.connect(self._buscar_actualizacion)
        fila.addWidget(self.btn_buscar_act)
        self.btn_instalar_act = QPushButton("Actualizar", objectName="primario")
        self.btn_instalar_act.clicked.connect(self._instalar_actualizacion)
        self.btn_instalar_act.hide()
        fila.addWidget(self.btn_instalar_act)
        fila.addStretch()
        lay.addLayout(fila)
        self.estado_act = QLabel(objectName="sub")
        self.estado_act.setWordWrap(True)
        self.estado_act.hide()
        lay.addWidget(self.estado_act)

    def _estado_actualizacion(self, texto, tipo="sub"):
        self.estado_act.setText(texto)
        self.estado_act.setObjectName(tipo)
        self.estado_act.style().unpolish(self.estado_act)
        self.estado_act.style().polish(self.estado_act)
        self.estado_act.show()

    def _en_segundo_plano(self, paso, funcion):
        def correr():
            try:
                resultado = funcion()
            except ACT.ErrorActualizacion as e:
                resultado = e
            except Exception as e:  # cualquier otro fallo se muestra, no tumba la ventana
                resultado = ACT.ErrorActualizacion(str(e))
            self.actualizacion_lista.emit(paso, resultado)
        threading.Thread(target=correr, daemon=True).start()

    def _buscar_actualizacion(self):
        self.btn_buscar_act.setEnabled(False)
        self.btn_instalar_act.hide()
        self._estado_actualizacion("Buscando en GitHub…")
        self._en_segundo_plano("buscar", ACT.buscar)

    def _instalar_actualizacion(self):
        if self.indexando:
            self._estado_actualizacion("Se está actualizando el índice. Espera a que termine para actualizar.", "aviso")
            return
        r = QMessageBox.question(
            self, "Actualizar",
            f"Se instalará la versión {self.version_nueva} y el programa se reiniciará.\n"
            "Los ajustes, las ubicaciones y el índice se conservan.\n¿Continuar?")
        if r != QMessageBox.Yes:
            return
        self.btn_buscar_act.setEnabled(False)
        self.btn_instalar_act.setEnabled(False)
        self._estado_actualizacion(f"Instalando la versión {self.version_nueva}…")
        version = self.version_nueva
        self._en_segundo_plano("instalar", lambda: ACT.instalar(version, registro=lambda _: None))

    def _actualizacion_lista(self, paso, resultado):
        self.btn_buscar_act.setEnabled(True)
        self.btn_instalar_act.setEnabled(True)
        if isinstance(resultado, ACT.ErrorActualizacion):
            self._estado_actualizacion(str(resultado), "aviso")
            return
        if paso == "buscar":
            if resultado["hay_nueva"]:
                self.version_nueva = resultado["remota"]
                self.btn_instalar_act.setText(f"Actualizar a v{self.version_nueva}")
                self.btn_instalar_act.show()
                self._estado_actualizacion(f"Hay una versión nueva: v{self.version_nueva}.")
            elif not resultado["remota"]:
                self._estado_actualizacion("Aún no hay versiones publicadas en GitHub.")
            else:
                self._estado_actualizacion(f"✓ Tienes la última versión (v{VERSION}).")
            return
        self._estado_actualizacion(f"✓ Actualizado a v{ACT.version_local()}. Reiniciando…")
        QMessageBox.information(self, "Actualizar",
                                f"Se instaló la versión {ACT.version_local()}. El programa se reiniciará.")
        self.ajustes.sync()
        if BU.WINDOWS:
            # En Windows execv no reemplaza el proceso: se abre uno nuevo y este se cierra
            subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=str(SCRIPT_DIR))
            QApplication.quit()
        else:
            os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve())])

    # ── Tema claro / oscuro ────────────────────────────────────────────────

    def aplicar_tema(self, nombre):
        self.tema = nombre
        self.ajustes.setValue("tema", nombre)
        app = QApplication.instance()
        app.setPalette(paleta(nombre))
        app.setStyleSheet(estilo(nombre))
        for b, _, _ in getattr(self, "botones_nav", []):
            b.setIcon(icono_nav(b.property("icono"), nombre))
        self.btn_tema.setText("☀  Modo claro" if nombre == "oscuro" else "☾  Modo oscuro")

    def cambiar_tema(self):
        self.aplicar_tema("claro" if self.tema == "oscuro" else "oscuro")

    def closeEvent(self, evento):
        if self.indexando:
            self.indexando.set()
        evento.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Buscador")
    app.setDesktopFileName("buscador")
    app.setWindowIcon(QIcon(str(ICONO)))
    app.setStyle("Fusion")
    for ttf in (Path(__file__).resolve().parent / "fuentes").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(ttf))
    fuente = QFont()
    fuente.setFamilies(FUENTE_TEXTO)
    fuente.setPixelSize(13)
    app.setFont(fuente)
    sin_rueda = SinRueda(app)
    app.installEventFilter(sin_rueda)
    ventana = Ventana()
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
