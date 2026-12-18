# Buscador

Encuentra un libro en la NAS o en el servidor. Muestra la ruta exacta, cómo
llegar a él y dónde están sus variaciones. Tiene el mismo diseño y la misma
configuración que [PROCESAMIENTO_TM](https://github.com/kevinsoler313/PROCESAMIENTO_TM).

## Qué encuentra

Al buscar un código, por ejemplo `AR10585`, el programa separa los resultados
en tres grupos:

| Coincidencia | Qué es | Ejemplos |
|---|---|---|
| **Exacto** | El nombre es el código, sin importar mayúsculas, tildes ni extensión | `AR10585`, `AR10585.pdf` |
| **Variación** | El nombre lleva el código | `AR10585 OK`, `AR10585_final.pdf`, `AR-10585 (1)`, `AR10585-TOMO-2.pdf`, `ar10585 copia.pdf` |
| **Parecido** | Casi el mismo código: una letra o un número de más, de menos o cambiado | `AR1585`, `AR105851`, `ps190_…` en vez de `ps19_…` |

- **Parecidos.** Son opcionales. Los libros vecinos de la serie, como
  `AR10586`, no salen como parecidos, porque son otros libros.
- **Qué es cada resultado.** Para cada uno se indica si es una carpeta (con
  cuántas imágenes o subcarpetas tiene) o un archivo (con su tipo y tamaño), y
  en qué ubicación y carpeta está.

## Cómo llegar

Al elegir un resultado, el programa muestra:

- **El camino** desde la ubicación hasta el libro, por ejemplo
  `NAS Funza › INPUT › AR10585 OK`.
- **La ruta en este equipo.**
- **La ruta de red** (`smb://servidor/recurso/…`) y **la de Windows**
  (`\\servidor\recurso\…`). Solo aparecen si la ubicación está en un servidor.
  Cada ruta tiene su botón **Copiar**.
- **Botones para abrir** el libro o la carpeta donde está.
- **Si sigue en esa ruta.** Un aviso indica si el libro todavía está ahí o si se
  movió después de indexar.

## Índice

Recorrer una NAS completa tarda, así que el programa la recorre una vez y
guarda un índice en `~/.local/share/buscador/indice.sqlite`. Después cada
búsqueda es instantánea.

- **Qué guarda.** Las carpetas y los archivos. Las imágenes no se guardan una
  por una: en cada carpeta solo se cuentan las TIFF y JPG.
- **Qué se salta.** La papelera y las carpetas del sistema de la NAS
  (`#recycle`, `@eaDir`, `$RECYCLE.BIN`…).
- **Cuándo actualizarlo.** Usa **Actualizar índice** cuando haya libros nuevos
  o movidos. También se puede actualizar solo al abrir el programa, si el
  índice tiene más de 24 horas.
- **Detener.** Si lo detienes a mitad de camino, se sigue usando el índice
  anterior.

## Instalación (Ubuntu)

```bash
cd ~/Documentos
git clone https://github.com/kevinsoler313/BUSCADOR.git
cd BUSCADOR && bash instalar.sh
```

Queda "Buscador" en el menú y en el escritorio. Para actualizar, usa
**Configuración › Buscar actualización**.

## Uso

1. **Ubicaciones.** En **Configuración › Ubicaciones**, agrega la NAS o el
   servidor. Si es una NAS, primero conéctala en **Archivos › Otras
   ubicaciones** (`smb://servidor/recurso`) y después elige su carpeta. Ponle
   un nombre para reconocerla y deja que se indexe.
2. **Buscar.** En **Buscar**, escribe el código del libro y pulsa
   **Buscar** o la tecla Enter.
3. **Abrir.** Elige un resultado en **Dónde está**. En **Cómo llegar**,
   ábrelo o copia la ruta. También puedes abrirlo con doble clic en el
   resultado.

### Por línea de comandos

```bash
buscador_env/bin/python buscador.py --agregar "NAS Funza" /ruta/a/la/nas
buscador_env/bin/python buscador.py --indexar
buscador_env/bin/python buscador.py AR10585 --parecidos
```
