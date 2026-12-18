#!/usr/bin/env python3
# =============================================================================
# PROYECTO: Digitalización Libros Patrimoniales - Colombia
# SCRIPT:   buscador.py  ─  ÍNDICE Y BÚSQUEDA DE LIBROS EN LA NAS / SERVIDOR
# DESC:     · Ubicaciones: carpetas raíz donde buscar (la NAS montada, un
#             servidor SMB, un disco). Se guardan en el índice.
#           · Índice: recorre cada ubicación una vez y anota carpetas y archivos
#             (no cada imagen: en cada carpeta se cuentan las TIFF/JPG). Recorrer
#             una NAS tarda; buscar en el índice es instantáneo.
#           · Búsqueda de un libro (p. ej. AR10585):
#               Exacto     el nombre es el código (sin extensión ni mayúsculas)
#               Variación  el nombre lleva el código: "AR10585 OK",
#                          "AR10585_final.pdf", "AR-10585 (1)", "AR10585-TOMO-2"…
#               Parecido   casi el mismo código (errores de escritura): "AR1585",
#                          "ps190_…" en vez de "ps19_…"
#           · Rutas para llegar: la de este equipo, la de red (smb://) y la de
#             Windows (\\servidor\recurso\…), si la ubicación está en un servidor.
#           Funciona en Ubuntu y en Windows. El índice vive en el equipo:
#           ~/.local/share/buscador/indice.sqlite o %LOCALAPPDATA%\buscador\indice.sqlite.
# USO:      python3 buscador.py --agregar "NAS" /ruta/a/la/nas
#           python3 buscador.py --indexar            # todas las ubicaciones
#           python3 buscador.py AR10585 [--parecidos]
# =============================================================================

import argparse
import difflib
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

PERFIL = os.environ.get("BUSCADOR_PERFIL", "")
WINDOWS = os.name == "nt"
# Linux: ~/.local/share/buscador · Windows: %LOCALAPPDATA%\buscador
_DATOS = os.environ.get("LOCALAPPDATA") if WINDOWS else os.environ.get("XDG_DATA_HOME")
INDICE = Path(_DATOS or (Path.home() / ".local" / "share")) / "buscador" / \
    f"indice{('_' + PERFIL) if PERFIL else ''}.sqlite"

EXT_IMAGEN = {".tif", ".tiff", ".jpg", ".jpeg", ".png", ".jp2", ".bmp"}
# Carpetas de sistema o papelera que no se recorren
IGNORAR = {"$recycle.bin", "system volume information", "#recycle", "@eadir", "#snapshot", ".snapshot",
           "lost+found", "__pycache__", ".trash", ".trashes"}
# Palabras que se agregan al nombre de un libro sin cambiar de qué libro se trata
SUFIJOS = re.compile(r"(?:[\s_\-.]+(?:ok|final|ocr|copia|copy|definitivo|revisado|sin metadatos|"
                     r"en[_ ]proceso)|\s*\(\d+\))+$")


# ── Nombres ──────────────────────────────────────────────────────────────────

def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def sin_extension(nombre, es_carpeta):
    return nombre if es_carpeta else os.path.splitext(nombre)[0]


def clave(texto):
    """Solo letras y números, en minúscula y sin tildes: 'AR-10585 OK' → 'ar10585ok'."""
    return re.sub(r"[^a-z0-9]", "", _sin_tildes(texto).lower())


def clave_base(texto):
    """Clave sin los sufijos que no cambian el libro: 'AR10585_final (1)' → 'ar10585'."""
    t = _sin_tildes(texto).lower().strip()
    previo = None
    while previo != t:
        previo, t = t, SUFIJOS.sub("", t).strip()
    return clave(t) or clave(texto)


def contiene(c, q):
    """q está en c sin pegarse a otros dígitos: 'ar10585' está en 'ar10585ok' pero no en 'ar105851'."""
    inicio = c.find(q)
    while inicio >= 0:
        fin = inicio + len(q)
        antes_ok = inicio == 0 or not (c[inicio - 1].isdigit() and q[0].isdigit())
        despues_ok = fin == len(c) or not (c[fin].isdigit() and q[-1].isdigit())
        if antes_ok and despues_ok:
            return True
        inicio = c.find(q, inicio + 1)
    return False


def otro_numero(a, b):
    """True si solo cambian dígitos en la misma posición (AR10586 frente a AR10585):
    es otro libro de la serie, no un error de escritura."""
    return len(a) == len(b) and a != b and all(x == y or (x.isdigit() and y.isdigit()) for x, y in zip(a, b))


# ── Base de datos ────────────────────────────────────────────────────────────

def conectar(ruta=None):
    ruta = Path(ruta or INDICE)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(ruta), timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS ubicaciones (
            nombre TEXT PRIMARY KEY, ruta TEXT NOT NULL, indexado TEXT, entradas INTEGER DEFAULT 0,
            segundos REAL, error TEXT);
        CREATE TABLE IF NOT EXISTS entradas (
            ubicacion TEXT, ruta TEXT, nombre TEXT, carpeta INTEGER, tamano INTEGER, modificado REAL,
            imagenes INTEGER, subcarpetas INTEGER, clave TEXT, clave_base TEXT);
        CREATE INDEX IF NOT EXISTS i_entradas_ubicacion ON entradas(ubicacion);
    """)
    return con


def ubicaciones(con):
    filas = con.execute("SELECT nombre, ruta, indexado, entradas, segundos, error FROM ubicaciones "
                        "ORDER BY nombre COLLATE NOCASE").fetchall()
    return [dict(zip(("nombre", "ruta", "indexado", "entradas", "segundos", "error"), f)) for f in filas]


def agregar_ubicacion(con, nombre, ruta):
    nombre, ruta = nombre.strip(), os.path.abspath(ruta)
    if not nombre:
        raise ValueError("La ubicación necesita un nombre.")
    if con.execute("SELECT 1 FROM ubicaciones WHERE nombre = ?", (nombre,)).fetchone():
        raise ValueError(f"Ya hay una ubicación llamada «{nombre}».")
    con.execute("INSERT INTO ubicaciones (nombre, ruta) VALUES (?, ?)", (nombre, ruta))
    con.commit()


def quitar_ubicacion(con, nombre):
    with con:
        con.execute("DELETE FROM entradas WHERE ubicacion = ?", (nombre,))
        con.execute("DELETE FROM ubicaciones WHERE nombre = ?", (nombre,))


# ── Índice ───────────────────────────────────────────────────────────────────

class Cancelado(Exception):
    pass


def recorrer(raiz, avance=None, cancelar=None):
    """Entradas de la ubicación: cada carpeta (con sus imágenes contadas) y cada archivo
    que no es imagen. Las imágenes no se miran una por una (en una NAS es lento)."""
    pila = [Path(raiz)]
    carpetas = 0
    ultimo = 0.0
    while pila:
        if cancelar and cancelar():
            raise Cancelado
        actual = pila.pop()
        imagenes = subcarpetas = 0
        archivos = []
        try:
            with os.scandir(actual) as it:
                for e in it:
                    nombre = e.name
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if nombre.startswith(".") or nombre.lower() in IGNORAR:
                                continue
                            subcarpetas += 1
                            pila.append(Path(e.path))
                        elif e.is_file(follow_symlinks=False):
                            ext = os.path.splitext(nombre)[1].lower()
                            if ext in EXT_IMAGEN:
                                imagenes += 1
                            elif not nombre.startswith((".", "~$")) and nombre.lower() != "thumbs.db":
                                archivos.append(e)
                    except OSError:
                        continue
        except OSError:
            continue
        if actual != Path(raiz):
            try:
                mod = actual.stat().st_mtime
            except OSError:
                mod = None
            yield (str(actual), actual.name, 1, None, mod, imagenes, subcarpetas)
        for e in archivos:
            try:
                st = e.stat()
                yield (e.path, e.name, 0, st.st_size, st.st_mtime, 0, 0)
            except OSError:
                yield (e.path, e.name, 0, None, None, 0, 0)
        carpetas += 1
        if avance and time.monotonic() - ultimo > 0.3:
            ultimo = time.monotonic()
            avance(carpetas, str(actual))


def indexar(con, nombre, avance=None, cancelar=None):
    """Vuelve a recorrer una ubicación. Si se cancela o falla, queda el índice anterior."""
    fila = con.execute("SELECT ruta FROM ubicaciones WHERE nombre = ?", (nombre,)).fetchone()
    if not fila:
        raise ValueError(f"No existe la ubicación «{nombre}».")
    raiz = fila[0]
    if not Path(raiz).is_dir():
        msg = f"No se puede abrir {raiz}. ¿Está conectada la NAS o montado el servidor?"
        con.execute("UPDATE ubicaciones SET error = ? WHERE nombre = ?", (msg, nombre))
        con.commit()
        raise FileNotFoundError(msg)
    inicio = time.monotonic()
    filas = []
    for ruta, nom, es_carpeta, tamano, mod, imagenes, subcarpetas in recorrer(raiz, avance, cancelar):
        base = sin_extension(nom, es_carpeta)
        filas.append((nombre, ruta, nom, es_carpeta, tamano, mod, imagenes, subcarpetas, clave(base),
                      clave_base(base)))
    if cancelar and cancelar():
        raise Cancelado
    with con:
        con.execute("DELETE FROM entradas WHERE ubicacion = ?", (nombre,))
        con.executemany("INSERT INTO entradas VALUES (?,?,?,?,?,?,?,?,?,?)", filas)
        con.execute("UPDATE ubicaciones SET indexado = ?, entradas = ?, segundos = ?, error = NULL WHERE nombre = ?",
                    (datetime.now().isoformat(timespec="seconds"), len(filas), time.monotonic() - inicio, nombre))
    return len(filas)


# ── Búsqueda ─────────────────────────────────────────────────────────────────

ORDEN = {"exacto": 0, "variacion": 1, "parecido": 2}


def buscar(con, texto, parecidos=True, umbral=0.8, limite=500):
    """Resultados ordenados: exactos, variaciones y parecidos. Cada uno es un dict."""
    q = clave(texto)
    if len(q) < 2:
        return []
    columnas = "ubicacion, ruta, nombre, carpeta, tamano, modificado, imagenes, subcarpetas, clave, clave_base"
    vistos, salida = set(), []

    def agregar(fila, tipo, similitud=1.0):
        if fila[1] in vistos:
            return
        vistos.add(fila[1])
        d = dict(zip(columnas.split(", "), fila))
        d["coincidencia"], d["similitud"] = tipo, similitud
        salida.append(d)

    for fila in con.execute(f"SELECT {columnas} FROM entradas WHERE clave LIKE ?", (f"%{q}%",)):
        c, cb = fila[8], fila[9]
        if c == q:
            agregar(fila, "exacto")
        elif cb == q or contiene(c, q):
            agregar(fila, "variacion")

    if parecidos and len(q) >= 4:
        m = difflib.SequenceMatcher(None, "", q)
        for fila in con.execute(f"SELECT {columnas} FROM entradas WHERE length(clave_base) BETWEEN ? AND ?",
                                (len(q) - 3, len(q) + 3)):
            if fila[1] in vistos or otro_numero(fila[9], q):
                continue
            m.set_seq1(fila[9])
            if m.real_quick_ratio() >= umbral and m.quick_ratio() >= umbral:
                r = m.ratio()
                if r >= umbral:
                    agregar(fila, "parecido", r)

    salida.sort(key=lambda d: (ORDEN[d["coincidencia"]], -d["similitud"], not d["carpeta"],
                               d["nombre"].lower(), d["ruta"].lower()))
    return salida[:limite]


# ── Rutas para llegar ────────────────────────────────────────────────────────

def _montajes_red():
    """[(punto de montaje, servidor, recurso)] de los montajes cifs/smb de este equipo."""
    salida = []
    try:
        with open("/proc/mounts", encoding="utf-8") as f:
            for linea in f:
                partes = linea.split()
                if len(partes) >= 3 and partes[2] in ("cifs", "smb3", "smbfs") and partes[0].startswith("//"):
                    servidor, _, recurso = partes[0][2:].partition("/")
                    punto = partes[1].replace("\\040", " ")
                    salida.append((punto, servidor, recurso))
    except OSError:
        pass
    return sorted(salida, key=lambda m: -len(m[0]))


def _unidad_de_red(letra):
    """'Z:' → '\\\\servidor\\recurso' si es una unidad de red conectada en Windows; si no, None."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        largo = ctypes.c_ulong(len(buf))
        if ctypes.windll.mpr.WNetGetConnectionW(letra, buf, ctypes.byref(largo)) == 0:
            return buf.value
    except (AttributeError, OSError):
        pass
    return None


def _rutas_windows(ruta):
    """En Windows: una ruta \\\\servidor\\recurso\\… o de una unidad de red (Z:\\…)."""
    rutas = {"local": ruta}
    unc = None
    if ruta.startswith("\\\\"):
        unc = ruta
    elif re.match(r"^[A-Za-z]:", ruta):
        base = _unidad_de_red(ruta[:2].upper())
        if base:
            unc = base.rstrip("\\") + ruta[2:]
    if unc:
        partes = unc.lstrip("\\").split("\\")
        if len(partes) >= 2:
            rutas["windows"] = unc
            rutas["red"] = "smb://" + "/".join(partes)
    return rutas


def rutas_de(ruta):
    """{'local', 'red' (smb://…), 'windows' (\\\\servidor\\recurso\\…)}; las dos últimas si se pueden saber."""
    if WINDOWS:
        return _rutas_windows(ruta)
    rutas = {"local": ruta}
    m = re.search(r"/gvfs/smb-share:([^/]+)(/.*)?$", ruta)
    servidor = recurso = resto = None
    if m:
        params = dict(p.split("=", 1) for p in m.group(1).split(",") if "=" in p)
        servidor, recurso, resto = params.get("server"), params.get("share"), (m.group(2) or "")
    else:
        for punto, srv, rec in _montajes_red():
            if ruta == punto or ruta.startswith(punto.rstrip("/") + "/"):
                servidor, recurso, resto = srv, rec, ruta[len(punto.rstrip("/")):]
                break
    if servidor and recurso:
        rutas["red"] = f"smb://{servidor}/{recurso}{resto}"
        rutas["windows"] = "\\\\" + servidor + "\\" + recurso + resto.replace("/", "\\")
    return rutas


def camino(ruta, raiz, nombre_ubicacion):
    """Pasos desde la ubicación hasta el libro: ['NAS', 'PROYECTO', '2026', 'AR10585']."""
    try:
        partes = Path(ruta).relative_to(raiz).parts
    except ValueError:
        partes = Path(ruta).parts
    return [nombre_ubicacion, *partes]


def describir(d):
    if d["carpeta"]:
        if d["imagenes"]:
            texto = f"Carpeta · {d['imagenes']} imágenes"
            return texto + (f" · {d['subcarpetas']} subcarpetas" if d["subcarpetas"] else "")
        if d["subcarpetas"]:
            return f"Carpeta · {d['subcarpetas']} subcarpetas"
        return "Carpeta vacía"
    ext = os.path.splitext(d["nombre"])[1].upper().lstrip(".") or "Archivo"
    return f"{ext}" + (f" · {tamano_legible(d['tamano'])}" if d["tamano"] is not None else "")


def tamano_legible(n):
    if n is None:
        return ""
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unidad == "TB":
            return f"{n:.0f} {unidad}" if unidad in ("B", "KB") else f"{n:.1f} {unidad}".replace(".", ",")
        n /= 1024


# ── Línea de comandos ────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Busca libros en la NAS o el servidor")
    p.add_argument("texto", nargs="?", help="Código o nombre del libro")
    p.add_argument("--parecidos", action="store_true", help="Incluir nombres parecidos (errores de escritura)")
    p.add_argument("--agregar", nargs=2, metavar=("NOMBRE", "RUTA"), help="Agrega una ubicación")
    p.add_argument("--quitar", metavar="NOMBRE", help="Quita una ubicación y su índice")
    p.add_argument("--indexar", nargs="?", const="*", metavar="NOMBRE", help="Actualiza el índice")
    p.add_argument("--ubicaciones", action="store_true", help="Lista las ubicaciones")
    a = p.parse_args()
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    con = conectar()
    try:
        if a.agregar:
            agregar_ubicacion(con, *a.agregar)
            print(f"Ubicación agregada: {a.agregar[0]} → {a.agregar[1]}")
        if a.quitar:
            quitar_ubicacion(con, a.quitar)
            print(f"Ubicación quitada: {a.quitar}")
        if a.indexar:
            nombres = [u["nombre"] for u in ubicaciones(con)] if a.indexar == "*" else [a.indexar]
            for n in nombres:
                print(f"Indexando {n}…", flush=True)
                try:
                    total = indexar(con, n, lambda c, r: print(f"  {c} carpetas · {r}", flush=True))
                    print(f"  {total} entradas.")
                except FileNotFoundError as e:
                    print(f"  ❌ {e}")
        if a.ubicaciones:
            for u in ubicaciones(con):
                print(f"{u['nombre']}: {u['ruta']} · {u['entradas']} entradas · {u['indexado'] or 'sin indexar'}")
        if a.texto:
            res = buscar(con, a.texto, parecidos=a.parecidos)
            if not res:
                print("No se encontró.")
            for d in res:
                rutas = rutas_de(d["ruta"])
                print(f"[{d['coincidencia']}] {d['nombre']} · {describir(d)} · {d['ubicacion']}")
                print(f"    {rutas.get('windows') or rutas['local']}")
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
