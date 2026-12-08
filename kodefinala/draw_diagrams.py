"""
draw_diagrams.py
─────────────────────────────
Draws a decompSR story's diagram (as drawn by `code.py`'s `_dibujar`), in
full and split into N "partial diagrams" that together reconstruct it, in
two steps:

  1. From the source of truth, the story's record in the jsonl file, every
     diagram — each part and the full (original) one — is drawn three
     times: as an SVG image, as a TikZ (LaTeX) image and as an ASCII
     (plain-text) image.
  2. Each SVG, TikZ and ASCII image is rasterised to a PNG copy, so the
     PNGs show exactly what the SVG, TikZ and ASCII images hold.

Two splitting models are available via --split-mode:

  • cut (default): every node belongs to exactly one partial diagram (no
    node is duplicated); adjacent partial diagrams are joined by exactly
    one edge, with one endpoint in each — drawn as a short off-canvas
    "stub" arrow in both images, labeled with the neighbouring node and the
    part it lives in. --parts/--split-sizes count chain NODES.

  • overlap: adjacent partial diagrams instead share their boundary
    ("hinge") node, so every chain edge lands fully inside exactly one
    diagram — nothing is cut. This is how to get equal-sized parts with an
    exact edge count each (impossible under "cut" whenever the chain's edge
    count isn't a multiple of --parts). --parts/--split-sizes count chain
    EDGES, and the connector hint becomes a "(also part N)" annotation on
    the shared hinge node instead of a stub arrow.

The split runs along the story's main reasoning chain: the shortest path
between the two entities named in the question (the same nhop chain the
original pipeline already computes for its V3 node-mapping). Clean stories
are literally that chain; noisy stories hang extra branches off chain nodes.
Assigning every non-chain node to whichever chain segment(s) it's still
attached to (after cutting or overlapping) gives the above properties for
free — as long as no noise edge directly bridges two unrelated segments.
That case is detected and reported rather than silently mis-drawn.

Usage (single story or a batch — pick IDs explicitly, or take the first N):
    python draw_diagrams.py \\
        --jsonl NOMBRES-EXACTOS/dataset-nombres-exactos-solo-texto-21632.jsonl \\
        --ids xPxTfatd,caBCjmv4 --parts 3 --out-dir partial-diagrams/

    python draw_diagrams.py \\
        --jsonl NOMBRES-EXACTOS/dataset-nombres-exactos-solo-texto-21632.jsonl \\
        --first-n 20 --nhops 5 --parts 2

Outputs, one subfolder per story ID under --out-dir (default ./partial-diagrams
next to the jsonl file), for each diagram D (diagram_part1of3 ... diagram_part3of3,
and diagram_original, the full diagram):
    <out-dir>/<id>/D.svg                      (step 1: the SVG image)
    <out-dir>/<id>/D.tex                      (step 1: the TikZ image, a standalone LaTeX document)
    <out-dir>/<id>/D.txt                      (step 1: the ASCII image)
    <out-dir>/<id>/D.png                      (step 2: the SVG image, rasterised)
    <out-dir>/<id>/D.tikz.png                 (step 2: the TikZ image, rasterised)
    <out-dir>/<id>/D.ascii.png                (step 2: the ASCII image, rasterised)
plus
    <out-dir>/<id>/diagram_connections.json   (manifest of the parts and crossing edges)

Rasterising an SVG needs cairosvg (pip install cairosvg, which needs the
cairo library: brew install cairo) or librsvg's rsvg-convert on the PATH.
Rasterising a TikZ image needs pdflatex (with the TikZ and standalone
packages) and Ghostscript's gs. The ASCII images are rasterised with
Pillow. --no-raster skips step 2.

A story whose graph can't be cleanly cut at the requested --parts/--split-sizes
(see construir_particiones) is reported and skipped; the rest of the batch continues.
"""

import os, sys, json, re, argparse, math, shutil, subprocess, tempfile
import numpy as np
import networkx as nx
import matplotlib
matplotlib.use('Agg')
# The same drawing gives the same SVG on every run: matplotlib otherwise
# names its SVG elements with random ids (and dates the file, see savefig).
matplotlib.rcParams['svg.hashsalt'] = 'decompsr'
import matplotlib.pyplot as plt
from matplotlib.markers import MarkerStyle
from matplotlib.path import Path

# ══════════════════════════════════════════════════════════
# Node shapes — 'circle'/'square' are plain matplotlib markers; 'blob' is a
# fixed wobbly-polygon Path (same seed every run, so it's reproducible)
# passed straight through to nx.draw_networkx_nodes' node_shape param, which
# forwards it to ax.scatter(marker=...).
# ══════════════════════════════════════════════════════════
def _blob_marker_path(n=14, wobble=0.12, seed=7):
    """A gentle organic 'blob' outline used as the scatter marker for --shape blob."""
    rng = np.random.RandomState(seed)
    angles = np.linspace(0, 2*np.pi, n, endpoint=False)
    radii = 1 + rng.uniform(-wobble, wobble, size=n)
    pts = np.stack([radii*np.cos(angles), radii*np.sin(angles)], axis=1)
    verts = np.vstack([pts, pts[0]])
    codes = [Path.MOVETO] + [Path.LINETO]*(n-1) + [Path.CLOSEPOLY]
    return Path(verts, codes)

_BLOB_MARKER = _blob_marker_path()

def _node_shape_marker(shape):
    """matplotlib marker (or Path) for nx.draw_networkx_nodes' node_shape param.
    Returns None for 'none' — caller skips drawing the node marker entirely."""
    return {'circle': 'o', 'square': 's', 'blob': _BLOB_MARKER, 'none': None}[shape]

# ══════════════════════════════════════════════════════════
# Step 2: rasterising the SVG, TikZ and ASCII images drawn in step 1.
# ══════════════════════════════════════════════════════════
RASTER_DPI = 120        # the dpi the PNGs were drawn at before they were rasterised SVGs
ASCII_FONT_SIZE = 14    # px; the ASCII PNGs are rendered in matplotlib's DejaVu Sans Mono
ASCII_MARGIN = 20       # px of white around the ASCII text
MIN_PT_POR_UNIDAD = 48  # pt; diagrams are never drawn smaller than this per layout unit (see dibujar_particion)

CAIRO_MAX_PX = 32767           # cairo can't make an image wider or taller than this,
CAIRO_MAX_AREA = 2**31 // 4 - 2**24  # nor one of 2GB or more (4 bytes a pixel): it segfaults

def _dpi_que_cabe(ruta_svg, dpi):
    """
    `dpi`, or — for an SVG too large for cairo to rasterise at `dpi` (a
    2048-hop story can be) — the largest dpi it fits at. matplotlib writes
    the SVG's width and height in points.
    """
    with open(ruta_svg, encoding='utf-8') as f:
        cabecera = f.read(2000)
    medidas = [float(m) for m in re.findall(r'\b(?:width|height)="([\d.]+)pt"', cabecera)[:2]]
    if len(medidas) < 2:
        return dpi
    ancho, alto = medidas[0] / 72, medidas[1] / 72    # inches
    reducido = math.floor(min(dpi, CAIRO_MAX_PX / max(ancho, alto), (CAIRO_MAX_AREA / (ancho * alto)) ** 0.5))
    if reducido == dpi:
        return dpi
    print(f"  ℹ️  {os.path.basename(ruta_svg)} is too large for {dpi} dpi: rasterising it at {reducido} dpi")
    return reducido

def rasterizador_svg():
    """
    The function that rasterises an SVG to a PNG at a given dpi (lowered for
    an SVG too large for it, see _dpi_que_cabe): cairosvg's, or else one
    running librsvg's rsvg-convert. Raises RuntimeError when neither is
    available.
    """
    try:
        import cairosvg
    except (ImportError, OSError):  # OSError: cairosvg installed, but the cairo library is missing
        pass
    else:
        def rasterizar(ruta_svg, ruta_png, dpi):
            dpi = _dpi_que_cabe(ruta_svg, dpi)
            cairosvg.svg2png(url=ruta_svg, write_to=ruta_png, dpi=dpi, background_color='white')
        return rasterizar

    rsvg = shutil.which('rsvg-convert')
    if rsvg:
        def rasterizar(ruta_svg, ruta_png, dpi):
            dpi = _dpi_que_cabe(ruta_svg, dpi)
            subprocess.run([rsvg, '--dpi-x', str(dpi), '--dpi-y', str(dpi), '--background-color', 'white',
                            '--format', 'png', '--output', ruta_png, ruta_svg], check=True)
        return rasterizar

    raise RuntimeError("Can't rasterise SVGs: install cairosvg (pip install cairosvg; it needs the cairo "
                       "library, e.g. brew install cairo) or librsvg's rsvg-convert, or pass --no-raster.")

def rasterizador_tikz():
    """
    The function that rasterises a standalone TikZ document to a PNG at a
    given dpi: pdflatex compiles it to a PDF, which Ghostscript rasterises.
    Raises RuntimeError when either is missing.
    """
    pdflatex, gs = shutil.which('pdflatex'), shutil.which('gs')
    if not (pdflatex and gs):
        raise RuntimeError("Can't rasterise TikZ diagrams: they need pdflatex (a TeX distribution with TikZ "
                           "and standalone, e.g. MacTeX) and Ghostscript's gs, or pass --no-raster.")

    def rasterizar(ruta_tex, ruta_png, dpi):
        with tempfile.TemporaryDirectory() as tmp:
            compilado = subprocess.run([pdflatex, '-interaction=nonstopmode', '-halt-on-error',
                                        '-output-directory', tmp, ruta_tex],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if compilado.returncode:
                errores = [l for l in compilado.stdout.splitlines() if l.startswith('!')]
                raise RuntimeError(f"pdflatex failed: {errores[0] if errores else compilado.stdout[-500:]}")
            ruta_pdf = os.path.join(tmp, os.path.splitext(os.path.basename(ruta_tex))[0] + '.pdf')
            subprocess.run([gs, '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=png16m', f'-r{dpi}',
                            '-dTextAlphaBits=4', '-dGraphicsAlphaBits=4', f'-sOutputFile={ruta_png}', ruta_pdf],
                           check=True)
    return rasterizar

def rasterizar_ascii(ruta_txt, ruta_png, font_size=ASCII_FONT_SIZE, margen=ASCII_MARGIN):
    """Renders a plain-text diagram as black monospaced text on white, one grid cell per character."""
    from PIL import Image, ImageDraw, ImageFont
    fuente = ImageFont.truetype(os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf', 'DejaVuSansMono.ttf'),
                                font_size)
    with open(ruta_txt, encoding='utf-8') as f:
        lineas = f.read().rstrip('\n').split('\n')
    ascent, descent = fuente.getmetrics()
    ancho_celda, alto_celda = fuente.getlength('M'), ascent + descent
    ancho = math.ceil(max(len(l) for l in lineas) * ancho_celda) + 2*margen
    alto = len(lineas) * alto_celda + 2*margen
    img = Image.new('RGB', (ancho, alto), 'white')
    dibujo = ImageDraw.Draw(img)
    for i, linea in enumerate(lineas):
        dibujo.text((margen, margen + i*alto_celda), linea, font=fuente, fill='black')
    img.save(ruta_png)

# ══════════════════════════════════════════════════════════
# Copied unchanged from code.py — the layout/sizing helpers this script
# reuses so partial diagrams stay visually consistent with the full ones.
# ══════════════════════════════════════════════════════════
def obtener_offset(dir_texto):
    """Translates a text direction into a Cartesian coordinate modifier (dx, dy)."""
    texto = dir_texto.lower().replace("_", "-")
    offsets = {
        'top': (0,1), 'north': (0,1), 'down': (0,-1), 'bottom': (0,-1), 'south': (0,-1),
        'left': (-1,0), 'west': (-1,0), 'right': (1,0), 'east': (1,0),
        'top-left': (-1,1), 'upper-left': (-1,1), 'north-west': (-1,1),
        'top-right': (1,1), 'upper-right': (1,1), 'north-east': (1,1),
        'down-left': (-1,-1), 'bottom-left': (-1,-1), 'lower-left': (-1,-1), 'south-west': (-1,-1),
        'down-right': (1,-1), 'bottom-right': (1,-1), 'lower-right': (1,-1), 'south-east': (1,-1),
    }
    return offsets.get(texto, (0, 0))

def proyectar_sin_colision(pos_dict, xi, yi, dx, dy):
    """Nearest free spot in direction (dx, dy) from (xi, yi), avoiding node overlap."""
    p0 = (xi+dx, yi+dy)
    if p0 not in pos_dict.values(): return p0
    for m in range(1, 6):
        for p in [(xi+dx*m-dy*m, yi+dy*m+dx*m),
                  (xi+dx*m+dy*m, yi+dy*m-dx*m),
                  (xi+dx*(m+1),  yi+dy*(m+1))]:
            if p not in pos_dict.values(): return p
    return (xi+dx+1, yi+dy+1)

def _build_pos(dato):
    """Absolute (x, y) layout for every node: clean coords + noise adjustments."""
    pos = {}
    for nodo, coords in dato.get('original', {}).items():
        if isinstance(coords, list) and len(coords) == 2:
            pos[nodo] = (coords[0], coords[1])

    if not dato.get('clean', True):
        for nodo, coords in dato.get('supporting_noise', {}).items():
            if isinstance(coords, list) and len(coords) == 2:
                pos[nodo] = (coords[0], coords[1])

        for dict_name in ['disconnected_noise', 'irrelevant_noise']:
            for rel, direccion in dato.get(dict_name, {}).items():
                partes = rel.split(':')
                if len(partes) == 2:
                    na, nb = partes
                    dx, dy = obtener_offset(direccion)
                    if nb in pos and na not in pos:
                        pos[na] = proyectar_sin_colision(pos, pos[nb][0], pos[nb][1], dx, dy)
                    elif na in pos and nb not in pos:
                        pos[nb] = proyectar_sin_colision(pos, pos[na][0], pos[na][1], -dx, -dy)
    return pos

def _tamanios(k, es_clean):
    """(node_size, font_size, edge_width, figsize) based on graph complexity k."""
    if k <= 5:  return 2200, 9, 2, (6,6)
    if k <= 8:  return (2200,9,2,(6,6))   if es_clean else (1500,9,2,(7,7))
    if k <= 10: return (1800,9,2,(7,7))   if es_clean else (1500,9,2,(7,7))
    if k <= 20: return (1500,9,1.5,(7,7)) if es_clean else (1200,8,1.5,(9,9))
    if k == 50: return (550,8,1,(8,8))    if es_clean else (470,7.3,1,(12,12))
    return (550,9.5,0.8,(16,16)) if es_clean else (420,9,0.6,(22,22))

# ══════════════════════════════════════════════════════════
# New logic: parse the story graph, find the main chain, cut it into parts.
# ══════════════════════════════════════════════════════════
def analizar_historia(dato, pos):
    """
    Parses dato['data'] the same way `_dibujar` does, returning:
      G                — undirected nx.Graph of every story edge (for connectivity)
      aristas_historia  — list of (u, v) pairs in the order they were written
      ag_preg           — question entities (in order), restricted to those with a position
    """
    texto_limpio = re.sub(r'\(\d+\)', '', dato.get('data', ''))
    aristas_historia = []
    G = nx.Graph()
    G.add_nodes_from(pos.keys())
    for frase in texto_limpio.strip().split('\n'):
        ents = re.findall(r'\bX[A-Z0-9]+\b', frase)
        if len(ents) >= 2 and ents[0] in pos and ents[1] in pos:
            aristas_historia.append((ents[0], ents[1]))
            G.add_edge(ents[0], ents[1])

    pregunta_limpia = re.sub(r'\(\d+\)', '', dato.get('question', ''))
    ag_preg = [ag for ag in re.findall(r'\bX[A-Z0-9]+\b', pregunta_limpia) if ag in pos]
    return G, aristas_historia, ag_preg

def dividir_cadena(chain, num_parts, tam_manual=None, solape=False):
    """
    Splits the chain (list of node ids) into contiguous, near-equal chunks.

    By default (solape=False) this divides the chain's NODE count: no node
    is shared between chunks, so a boundary edge is "cut" and later drawn as
    a stub connector in both images (see construir_particiones).

    With solape=True it divides the chain's EDGE count instead: consecutive
    chunks share their boundary ("hinge") node, so every original edge ends
    up fully inside exactly one chunk — nothing is cut (see
    construir_particiones_solapadas). --split-sizes / --parts are counted in
    edges in this mode, e.g. sizes [2,2] on a 4-edge chain gives two equal
    2-edge/3-node halves sharing their middle node.
    """
    total = len(chain) - 1 if solape else len(chain)
    unidad = "edges" if solape else "nodes"
    if tam_manual:
        if sum(tam_manual) != total:
            raise ValueError(f"--split-sizes sums to {sum(tam_manual)} but the chain has {total} {unidad}.")
        if any(s < 1 for s in tam_manual):
            raise ValueError("--split-sizes entries must all be >= 1.")
        sizes = tam_manual
    else:
        if num_parts < 2:
            raise ValueError("--parts must be >= 2.")
        if num_parts > total:
            raise ValueError(f"--parts={num_parts} exceeds the chain's {unidad} count ({total}) between the question entities.")
        base, extra = divmod(total, num_parts)
        sizes = [base + (1 if i < extra else 0) for i in range(num_parts)]

    chunks, idx = [], 0
    for s in sizes:
        chunks.append(chain[idx: idx + s + 1] if solape else chain[idx: idx+s])
        idx += s
    return chunks

def construir_particiones(G, chain_chunks, pos):
    """
    Cuts the chain between consecutive chunks and assigns every node in G to
    exactly one chunk's partition. Raises ValueError if a non-chain edge
    would bridge two different chunks (can't be cleanly split at this cut).
    Nodes with no path back to any chain node (fully isolated clusters) are
    attached to whichever partition currently holds their nearest neighbour.

    Returns: node_to_part (dict), cut_edges (list of (u, v) per boundary)
    """
    num_parts = len(chain_chunks)
    cut_edges = []
    for i in range(num_parts - 1):
        u, v = chain_chunks[i][-1], chain_chunks[i+1][0]
        if not G.has_edge(u, v):
            raise ValueError(f"Expected a chain edge between {u} and {v} — chain is not a simple path in the story graph.")
        cut_edges.append((u, v))

    G_work = G.copy()
    G_work.remove_edges_from(cut_edges)

    chain_node_to_chunk = {n: i for i, chunk in enumerate(chain_chunks) for n in chunk}

    node_to_part = {}
    chunk_to_component = {}
    unassigned_components = []

    for comp in nx.connected_components(G_work):
        chunks_present = {chain_node_to_chunk[n] for n in comp if n in chain_node_to_chunk}
        if len(chunks_present) > 1:
            culpables = comp & set(chain_node_to_chunk)
            raise ValueError(
                f"Cannot split into {num_parts} parts: a story edge connects chain segments "
                f"{sorted(chunks_present)} through node(s) {sorted(culpables)}. "
                f"Try a different --parts / --split-sizes."
            )
        if len(chunks_present) == 1:
            part_idx = next(iter(chunks_present))
            if part_idx in chunk_to_component:
                raise ValueError(f"Chain segment {part_idx} ended up split into disconnected pieces — story graph isn't a simple tree.")
            chunk_to_component[part_idx] = comp
            for n in comp:
                node_to_part[n] = part_idx
        else:
            unassigned_components.append(comp)

    missing = set(range(num_parts)) - set(chunk_to_component)
    if missing:
        raise ValueError(f"Could not locate chain segment(s) {sorted(missing)} after cutting.")

    # Nodes with no path back to the chain at all (rare, fully isolated
    # clusters): attach to whichever partition has the closest node.
    for comp in unassigned_components:
        mejor_part, mejor_dist = 0, float('inf')
        for n in comp:
            if n not in pos: continue
            for m, part_idx in node_to_part.items():
                if m not in pos: continue
                d = (pos[n][0]-pos[m][0])**2 + (pos[n][1]-pos[m][1])**2
                if d < mejor_dist:
                    mejor_dist, mejor_part = d, part_idx
        for n in comp:
            node_to_part[n] = mejor_part

    return node_to_part, cut_edges

def construir_particiones_solapadas(G, chain_chunks, pos):
    """
    Overlap-split counterpart to construir_particiones: `chain_chunks` here
    already share their boundary ("hinge") node between consecutive chunks
    (see dividir_cadena(..., solape=True)), so nothing is cut — every chain
    edge lands fully inside exactly one chunk. Assigns every non-chain
    (noise) node to whichever chunk(s) it's connected to. A noise edge that
    would bridge two non-adjacent chunks is still reported as an error;
    one that only touches a shared hinge (two adjacent chunks) is fine.

    Returns: node_to_parts (dict: node -> set of part indices)
    """
    num_parts = len(chain_chunks)
    chain_node_to_parts = {}
    for i, chunk in enumerate(chain_chunks):
        for n in chunk:
            chain_node_to_parts.setdefault(n, set()).add(i)

    chain_edges = {frozenset((u, v)) for chunk in chain_chunks for u, v in zip(chunk, chunk[1:])}

    G_noise = G.copy()
    for u, v in list(G_noise.edges()):
        if frozenset((u, v)) in chain_edges:
            G_noise.remove_edge(u, v)

    node_to_parts = {n: set(partes) for n, partes in chain_node_to_parts.items()}
    unassigned_components = []

    for comp in nx.connected_components(G_noise):
        parts_tocados = set()
        for n in comp:
            parts_tocados |= chain_node_to_parts.get(n, set())
        if not parts_tocados:
            unassigned_components.append(comp)
            continue
        if max(parts_tocados) - min(parts_tocados) > 1:
            raise ValueError(
                f"Cannot split into {num_parts} parts: a story edge connects non-adjacent "
                f"segments {sorted(parts_tocados)} through node(s) {sorted(comp)}. "
                f"Try a different --parts / --split-sizes."
            )
        for n in comp:
            node_to_parts.setdefault(n, set()).update(parts_tocados)

    # Nodes with no path back to the chain at all (rare, fully isolated
    # clusters): attach to whichever partition has the closest node.
    for comp in unassigned_components:
        mejor_part, mejor_dist = 0, float('inf')
        for n in comp:
            if n not in pos: continue
            for m, partes in node_to_parts.items():
                if m not in pos: continue
                d = (pos[n][0]-pos[m][0])**2 + (pos[n][1]-pos[m][1])**2
                if d < mejor_dist:
                    mejor_dist, mejor_part = d, next(iter(partes))
        for n in comp:
            node_to_parts.setdefault(n, set()).add(mejor_part)

    return node_to_parts

def _renderizar_ascii_particion(pos, pos_sub, etiquetas, edges_sub, stubs, mapa, version, hinge_suffixes=None):
    """
    Renders one partition as a plain-text diagram: node labels placed on an
    integer grid (the same x,y layout used for the other formats), joined by
    -, |, \\, / line characters, with cut-edge stubs drawn as short arrows
    annotated with the neighbouring part. No color or shape — text only.

    `hinge_suffixes` (overlap split mode only): {node: " (also part N)"} —
    appended directly to a shared hinge node's own label.
    """
    if not pos_sub:
        return '(empty partition)\n'
    hinge_suffixes = hinge_suffixes or {}

    etiquetar_otro = (lambda n: n) if version == 'V1' else (lambda n: mapa.get(n, n))

    # One grid step from each stub's boundary node toward its neighbour.
    stub_targets = {}
    for (boundary_node, other_node, _idx) in stubs:
        bx, by = pos[boundary_node]
        ox, oy = pos[other_node]
        dx = (ox > bx) - (ox < bx)
        dy = (oy > by) - (oy < by)
        if dx == 0 and dy == 0:
            dx = 1
        stub_targets[boundary_node, other_node] = (bx + dx, by + dy)

    all_x = [c[0] for c in pos_sub.values()] + [t[0] for t in stub_targets.values()]
    all_y = [c[1] for c in pos_sub.values()] + [t[1] for t in stub_targets.values()]
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)

    label_w = max([len(str(lbl)) + len(hinge_suffixes.get(n, '')) for n, lbl in etiquetas.items()] + [1])
    CW, CH = label_w + 3, 3

    def anchor(x, y):
        return round((max_y - y) * CH) + CH // 2, round((x - min_x) * CW)

    grid, protegido = {}, set()

    def colocar_texto(row, col, texto):
        for i, ch in enumerate(texto):
            if (row, col + i) in protegido:
                continue
            grid[(row, col + i)] = ch
            protegido.add((row, col + i))

    node_anchor = {}
    for n, (x, y) in pos_sub.items():
        r, c = anchor(x, y)
        node_anchor[n] = (r, c)
        colocar_texto(r, c, str(etiquetas.get(n, n)) + hinge_suffixes.get(n, ''))

    def caracter_linea(dr, dc):
        if dr == 0: return '-'
        if dc == 0: return '|'
        return '\\' if (dr > 0) == (dc > 0) else '/'

    def trazar_linea(r1, c1, r2, c2):
        dr, dc = r2 - r1, c2 - c1
        if dr == 0 and dc == 0:
            return
        char = caracter_linea(dr, dc)

        def _colocar(r, c):
            if (r, c) in protegido:
                return
            existente = grid.get((r, c))
            grid[(r, c)] = char if existente in (None, char) else '+'

        if dr == 0:
            # Horizontal: one '-' per column.
            paso = 1 if dc > 0 else -1
            for c in range(c1 + paso, c2, paso):
                _colocar(r1, c)
        elif dc == 0:
            # Vertical: one '|' per row.
            paso = 1 if dr > 0 else -1
            for r in range(r1 + paso, r2, paso):
                _colocar(r, c1)
        else:
            # Diagonal: exactly one '\' or '/' per row, column interpolated —
            # never more than one diagonal character on the same row.
            paso = 1 if dr > 0 else -1
            for r in range(r1 + paso, r2, paso):
                c = round(c1 + dc * (r - r1) / dr)
                _colocar(r, c)

    for (u, v) in edges_sub:
        if u in node_anchor and v in node_anchor:
            r1, c1 = node_anchor[u]
            r2, c2 = node_anchor[v]
            trazar_linea(r1, c1, r2, c2)

    for (boundary_node, other_node, other_idx) in stubs:
        if boundary_node not in node_anchor:
            continue
        r1, c1 = node_anchor[boundary_node]
        tx, ty = stub_targets[boundary_node, other_node]
        r2, c2 = anchor(tx, ty)
        trazar_linea(r1, c1, r2, c2)
        bx, by = pos[boundary_node]
        flecha = {(0, 1): '^', (0, -1): 'v', (1, 0): '>', (-1, 0): '<'}.get(
            ((tx > bx) - (tx < bx), (ty > by) - (ty < by)), '*')
        if (r2, c2) not in protegido:
            grid[(r2, c2)] = flecha
        texto = f" part {other_idx+1}: {etiquetar_otro(other_node)}"
        # Grow the caption away from the boundary node — a leftward-pointing
        # stub must not walk the caption back rightward over the node's own
        # label (this is what was clobbering single-node partitions cut on
        # both sides, e.g. the middle parts of a 4-way split).
        start_col = c2 - len(texto) if c2 < c1 else c2 + 1
        colocar_texto(r2, start_col, texto)

    if not grid:
        return '(empty)\n'
    min_r, max_r = min(r for r, _ in grid), max(r for r, _ in grid)
    min_c, max_c = min(c for _, c in grid), max(c for _, c in grid)
    lineas = [''.join(grid.get((r, c), ' ') for c in range(min_c, max_c+1)).rstrip()
              for r in range(min_r, max_r+1)]
    return '\n'.join(lineas) + '\n'

def _tex(texto):
    """`texto` with LaTeX's special characters escaped."""
    especiales = {'\\': r'\textbackslash{}', '{': r'\{', '}': r'\}', '#': r'\#', '$': r'\$', '%': r'\%',
                  '&': r'\&', '_': r'\_', '^': r'\^{}', '~': r'\~{}'}
    return ''.join(especiales.get(ch, ch) for ch in str(texto))

def _num(x):
    """`x` in fixed-point notation, which TikZ can parse (it can't read 1e-15)."""
    texto = f"{x:.4f}".rstrip('0').rstrip('.')
    return '0' if texto in ('', '-0') else texto

def _renderizar_tikz_particion(pos, pos_sub, etiquetas, edges_sub, color_de, flecha_consulta, hinge_info,
                               stubs, escala, shape, node_size, font_size, edge_w):
    """
    Renders one partition as a standalone LaTeX document holding a TikZ
    picture of the same drawing dibujar_particion makes with matplotlib:
    the same layout, colors, node shapes and sizes, query arrow, hinge
    annotations and stubs. Sizes are in points, and one layout unit is
    `escala` points — as many as matplotlib gives it — so the two
    renderings match.

    `color_de` maps each node to its fill color, `flecha_consulta` is the
    (u, v) query arrow or None, `hinge_info` maps hinge nodes to their
    annotation, and `stubs` lists (boundary_node, (x, y) end, label).
    """
    tam = node_size ** 0.5                  # marker size (pt) of a scatter marker of area node_size
    anotacion = max(6, font_size-1)

    def color(hexa):
        return hexa.lstrip('#').upper()

    # Coordinates are taken from the lowest, leftmost node: absolute ones,
    # times the large scale of a zoomed-in part, can pass TeX's largest
    # dimension (~16000pt).
    origen = (min(x for x, _ in pos_sub.values()), min(y for _, y in pos_sub.values()))

    def punto(xy, parentesis=True):
        texto = f"{_num(xy[0] - origen[0])},{_num(xy[1] - origen[1])}"
        return f"({texto})" if parentesis else texto

    def fuente(tamanio, estilo):
        return f"font=\\fontsize{{{_num(tamanio)}}}{{{_num(tamanio*1.2)}}}\\selectfont\\sffamily{estilo}"

    def discontinua(ancho):
        # matplotlib's '--' dash pattern, which scales with the line width
        return f"dash pattern=on {_num(3.7*ancho)}pt off {_num(1.6*ancho)}pt"

    negrita, cursiva = fuente(font_size, r'\bfseries'), fuente(anotacion, r'\itshape')

    nombre = {n: f"n{i}" for i, n in enumerate(sorted(pos_sub))}
    lineas = [
        r"\documentclass[tikz,border=36pt]{standalone}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{DejaVuSans}",          # matplotlib's default font
        r"\usetikzlibrary{arrows.meta}",
    ]
    lineas += [f"\\definecolor{{c{color(c)}}}{{HTML}}{{{color(c)}}}"
               for c in sorted(set(color_de.values()) | {'#FF8C00', '#1F77B4', '#555555'})]
    lineas += [r"\begin{document}",
               f"\\begin{{tikzpicture}}[x={_num(escala)}pt, y={_num(escala)}pt]"]

    for n in sorted(pos_sub):
        lineas.append(f"  \\coordinate ({nombre[n]}) at {punto(pos_sub[n])};")

    # Edges first, beneath the nodes, centre to centre as matplotlib draws them.
    for (u, v) in edges_sub:
        lineas.append(f"  \\draw[cFF8C00, line width={_num(edge_w)}pt] ({nombre[u]}) -- ({nombre[v]});")

    if shape != 'none':
        marcador = MarkerStyle(_node_shape_marker(shape))
        vertices = marcador.get_path().transformed(marcador.get_transform()).vertices[:-1] * tam
        for n in sorted(pos_sub):
            estilo = f"fill=c{color(color_de[n])}, draw=white, line width={_num(edge_w)}pt"
            if shape == 'circle':
                figura = f"circle[radius={_num(tam/2)}pt]"
            elif shape == 'square':
                figura = f"+({_num(-tam/2)}pt,{_num(-tam/2)}pt) rectangle +({_num(tam/2)}pt,{_num(tam/2)}pt)"
            else:
                figura = " -- ".join(f"+({_num(x)}pt,{_num(y)}pt)" for x, y in vertices) + " -- cycle"
            lineas.append(f"  \\path[{estilo}] ({nombre[n]}) {figura};")

    for n in sorted(pos_sub):
        lineas.append(f"  \\node[{negrita}, inner sep=0pt] at ({nombre[n]}) "
                      f"{{{_tex(etiquetas.get(n, n))}}};")

    if flecha_consulta:
        u, v = flecha_consulta
        # matplotlib's arc3,rad=0.2 is a quadratic Bézier whose control point
        # bends to the right of the u → v direction; drawn here as the same
        # curve's cubic control points. (TikZ's own `bend right` overflows
        # TeX's dimensions — "Dimension too large" — on long arrows.)
        (x1, y1), (x2, y2) = pos_sub[u], pos_sub[v]
        cx, cy = (x1+x2)/2 + 0.2*(y2-y1), (y1+y2)/2 - 0.2*(x2-x1)
        c1 = (x1 + 2/3*(cx-x1), y1 + 2/3*(cy-y1))
        c2 = (x2 + 2/3*(cx-x2), y2 + 2/3*(cy-y2))
        cabeza = 0.4 * max(8, node_size//30)   # matplotlib's -|> head, 0.4 of the arrowsize long and wide
        lineas.append(f"  \\draw[c1F77B4, line width={_num(edge_w+1.5)}pt, {discontinua(edge_w+1.5)}, "
                      f"-{{Triangle[length={_num(cabeza)}pt, width={_num(cabeza)}pt]}}, "
                      f"shorten <={_num(tam/2)}pt, shorten >={_num(tam/2)}pt] "
                      f"({nombre[u]}) .. controls {punto(c1)} and {punto(c2)} .. ({nombre[v]});")

    for n, txt in sorted(hinge_info.items()):
        lineas.append(f"  \\node[{cursiva}, c555555, anchor=base west, inner sep=0pt] "
                      f"at ([shift={{(8pt,-10pt)}}]{nombre[n]}) {{{_tex(txt)}}};")

    for (boundary_node, (sx, sy), texto) in stubs:
        bx, by = pos[boundary_node]
        dx, dy = sx - bx, sy - by
        ancla = ('south' if dy >= 0 else 'north') + (' west' if dx >= 0 else ' east')
        desplazamiento = f"({6 if dx >= 0 else -6}pt,{6 if dy >= 0 else -6}pt)"
        lineas.append(f"  \\draw[c555555, line width={_num(edge_w)}pt, {discontinua(edge_w)}, -{{Triangle[length=4pt, width=4pt]}}] "
                      f"({nombre[boundary_node]}) -- {punto((sx, sy))};")
        lineas.append(f"  \\node[{cursiva}, c555555, anchor={ancla}, inner sep=0pt] "
                      f"at ([shift={{{desplazamiento}}}]{punto((sx, sy), parentesis=False)}) {{{_tex(texto)}}};")

    lineas += [r"\end{tikzpicture}", r"\end{document}"]
    return '\n'.join(lineas) + '\n'

def buscar_frase(dato, u, v):
    """Finds the story sentence that introduces the edge between u and v, if any."""
    texto_limpio = re.sub(r'\(\d+\)', '', dato.get('data', ''))
    for frase in texto_limpio.strip().split('\n'):
        ents = re.findall(r'\bX[A-Z0-9]+\b', frase)
        if u in ents and v in ents:
            return frase.strip()
    return None

# ══════════════════════════════════════════════════════════
# Drawing one partial diagram
# ══════════════════════════════════════════════════════════
def dibujar_particion(dato, version, variante, p, num_parts, nodos_part, pos,
                       aristas_historia, cut_edges, ruta_guardado, mostrar_conector=True,
                       shape='circle', img_format='png', node_to_parts=None):
    """
    Draws partition `p`: only the nodes/edges inside it.

    Cut-split mode (node_to_parts=None, the default): plus, when
    `mostrar_conector` is True, a short dashed "stub" arrow toward every
    neighbouring partition it's cut from, labeled with the node and part
    number on the other side of that edge. With it False, the image shows
    only this partition's own nodes/edges, tightly cropped.

    Overlap-split mode (node_to_parts given, see construir_particiones_solapadas):
    there's nothing to cut — a shared "hinge" node is simply drawn (with its
    full edges) in every part it belongs to. When `mostrar_conector` is
    True, each hinge node's label is annotated with the other part(s) it
    also appears in.

    `shape` selects the node marker: 'circle' (default), 'square', 'blob'
    (a fixed organic wobbly-polygon outline), or 'none' (no marker — just the
    label text). Ignored when `img_format` is 'ascii'.

    `img_format` is the output format: 'png' or 'svg' (matplotlib, and must
    match `ruta_guardado`'s extension), 'tikz' — a standalone LaTeX document
    drawing the same picture with TikZ — or 'ascii' — a plain-text rendering
    with no color or shape, written as-is regardless of extension.
    """
    nodos_part = set(nodos_part)
    G_sub = nx.DiGraph()
    G_sub.add_nodes_from(sorted(nodos_part))  # sorted: the same order, so the same SVG, every run
    edges_sub = [(u, v) for (u, v) in aristas_historia if u in nodos_part and v in nodos_part]
    G_sub.add_edges_from(edges_sub)
    pos_sub = {n: pos[n] for n in sorted(nodos_part)}

    pregunta_limpia = re.sub(r'\(\d+\)', '', dato.get('question', ''))
    ag_preg = [ag for ag in re.findall(r'\bX[A-Z0-9]+\b', pregunta_limpia) if ag in pos]

    mapa = dato.get('node_mapping', {})
    if version == 'V1':
        etiquetas = {n: n for n in G_sub.nodes()}
    else:
        etiquetas = {n: mapa.get(n, n) for n in G_sub.nodes()}

    # Which cut edges touch this partition, and in which direction?
    stubs = []  # (boundary_node, other_node, other_part_idx)
    if mostrar_conector:
        for i, (u, v) in enumerate(cut_edges):
            if u in nodos_part and v not in nodos_part:
                stubs.append((u, v, i + 1))
            elif v in nodos_part and u not in nodos_part:
                stubs.append((v, u, i))

    # Overlap-split mode: which of this partition's nodes are hinges shared
    # with another part, and which other part(s)?
    hinge_info = {}  # node -> "also part N[, M...]"
    if node_to_parts and mostrar_conector:
        for n in sorted(nodos_part):
            otros = sorted(pp for pp in node_to_parts.get(n, {p}) if pp != p)
            if otros:
                palabra = "part" if len(otros) == 1 else "parts"
                hinge_info[n] = f"also {palabra} " + ", ".join(str(o+1) for o in otros)

    if img_format == 'ascii':
        try:
            hinge_suffixes = {n: f" ({txt})" for n, txt in hinge_info.items()}
            contenido = _renderizar_ascii_particion(pos, pos_sub, etiquetas, edges_sub, stubs, mapa, version,
                                                     hinge_suffixes=hinge_suffixes)
            with open(ruta_guardado, 'w', encoding='utf-8') as f:
                f.write(contenido)
            return True
        except Exception as e:
            print(f"  ⚠️  Error drawing part {p+1}: {e}")
            return False

    k        = dato.get('nhop', 1)
    es_clean = dato.get('clean', True)
    node_size, font_size, edge_w, figsize = _tamanios(k, es_clean)
    if version == 'V1':
        font_size = max(3, font_size - 1)

    if variante == 'NARANJA':
        colores = ['#FF9F00' for _ in G_sub.nodes()]
    else:
        colores = ['#1F77B4' if n in ag_preg else '#FF9F00' for n in G_sub.nodes()]

    STUB_LEN = 0.9
    stub_points = {}
    for (boundary_node, other_node, _idx) in stubs:
        bx, by = pos[boundary_node]
        ox, oy = pos[other_node]
        dx, dy = ox - bx, oy - by
        norm = (dx**2 + dy**2) ** 0.5 or 1.0
        stub_points[boundary_node, other_node] = (bx + dx/norm*STUB_LEN, by + dy/norm*STUB_LEN)

    xs = [c[0] for c in pos_sub.values()]
    ys = [c[1] for c in pos_sub.values()]
    all_xs = xs + [pt[0] for pt in stub_points.values()]
    all_ys = ys + [pt[1] for pt in stub_points.values()]
    margin = 0.6
    xlim = (min(all_xs)-margin, max(all_xs)+margin)
    ylim = (min(all_ys)-margin, max(all_ys)+margin)

    # A large layout in _tamanios' fixed figsize packs its nodes closer than
    # they are wide, so their labels run together: the figure grows with the
    # layout to keep at least MIN_PT_POR_UNIDAD points per layout unit.
    figsize = (max(figsize[0], (xlim[1]-xlim[0]) * MIN_PT_POR_UNIDAD / 72),
               max(figsize[1], (ylim[1]-ylim[0]) * MIN_PT_POR_UNIDAD / 72))

    # Preserve the original TODO variant's highlighted query arrow, in
    # the (rare) case both query entities land in the same partition.
    flecha_consulta = None
    if variante == 'TODO' and len(ag_preg) >= 2:
        n1, n2 = ag_preg[0], ag_preg[1]
        if n1 in nodos_part and n2 in nodos_part:
            try:    flecha_consulta = (n1, n2) if nx.has_path(G_sub, n1, n2) else (n2, n1)
            except: flecha_consulta = (n1, n2)

    def etiquetar_otro(n):
        return n if version == 'V1' else mapa.get(n, n)

    try:
        fig, ax = plt.subplots(figsize=figsize)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect('equal', adjustable='datalim')

        if shape != 'none':
            nx.draw_networkx_nodes(G_sub, pos_sub, ax=ax, node_color=colores,
                                   node_size=node_size, node_shape=_node_shape_marker(shape),
                                   edgecolors='white', linewidths=edge_w)
        nx.draw_networkx_labels(G_sub, pos_sub, labels=etiquetas, ax=ax,
                                font_color='black', font_weight='bold', font_size=font_size)
        nx.draw_networkx_edges(G_sub, pos_sub, ax=ax, edgelist=edges_sub,
                               edge_color='#FF8C00', width=edge_w, arrows=False)

        if flecha_consulta:
            nx.draw_networkx_edges(G_sub, pos_sub, ax=ax, edgelist=[flecha_consulta],
                                   edge_color='#1F77B4', width=edge_w+1.5,
                                   style='--', arrows=True, arrowstyle='-|>',
                                   arrowsize=max(8, node_size//30),
                                   connectionstyle="arc3,rad=0.2")

        for n, txt in hinge_info.items():
            x, y = pos_sub[n]
            ax.annotate(txt, xy=(x, y), xytext=(8, -10), textcoords='offset points',
                        fontsize=max(6, font_size-1), color='#555555', style='italic')

        for (boundary_node, other_node, other_idx) in stubs:
            bx, by = pos[boundary_node]
            sx, sy = stub_points[boundary_node, other_node]
            ax.annotate('', xy=(sx, sy), xytext=(bx, by),
                        arrowprops=dict(arrowstyle='-|>', color='#555555',
                                         lw=edge_w, linestyle='--'))
            # Anchor the label so it extends away from the arrow (avoids
            # clipping at the plot edge and overlapping the arrowhead).
            dx, dy = sx - bx, sy - by
            ha = 'left' if dx >= 0 else 'right'
            va = 'bottom' if dy >= 0 else 'top'
            offset = (6 if dx >= 0 else -6, 6 if dy >= 0 else -6)
            ax.annotate(f"part {other_idx+1}: {etiquetar_otro(other_node)}", xy=(sx, sy),
                        xytext=offset, textcoords='offset points', ha=ha, va=va,
                        fontsize=max(6, font_size-1), color='#555555', style='italic')

        plt.axis('off')
        if img_format == 'tikz':
            # The TikZ picture takes matplotlib's scale from this figure: the
            # points per layout unit, once the equal aspect has set the limits.
            ax.apply_aspect()
            (x0, _), (x1, _) = ax.transData.transform([(0, 0), (1, 0)])
            contenido = _renderizar_tikz_particion(
                pos, pos_sub, etiquetas, edges_sub, dict(zip(G_sub.nodes(), colores)), flecha_consulta,
                hinge_info, [(b, stub_points[b, o], f"part {i+1}: {etiquetar_otro(o)}") for (b, o, i) in stubs],
                (x1 - x0) * 72 / fig.dpi, shape, node_size, font_size, edge_w)
            with open(ruta_guardado, 'w', encoding='utf-8') as f:
                f.write(contenido)
        else:
            plt.savefig(ruta_guardado, bbox_inches='tight', pad_inches=0.5, dpi=120, format=img_format,
                        metadata={'Date': None} if img_format == 'svg' else None)
        return True
    except Exception as e:
        print(f"  ⚠️  Error drawing part {p+1}: {e}")
        return False
    finally:
        plt.close('all')

# ══════════════════════════════════════════════════════════
# Orchestration for one story
# ══════════════════════════════════════════════════════════
def dibujar_diagramas(dato, version, variante, num_parts, out_dir,
                      split_sizes=None, prefix=None, mostrar_conector=True,
                      shape='circle', solape=False, rasterizadores=None, raster_dpi=RASTER_DPI):
    """
    Splits `dato`'s diagram into `num_parts` partial diagrams and writes them,
    the full (original) diagram, and a JSON connections manifest into
    `out_dir`. Returns the manifest dict. With `num_parts` 0 the diagram
    isn't split: only the original is drawn.

    Step 1 draws every diagram from `dato` as an SVG (<name>.svg), as a
    standalone TikZ document (<name>.tex) and as an ASCII image (<name>.txt,
    plain text, no color or shape). Step 2 rasterises each to a PNG at
    `raster_dpi`: the SVG to <name>.png and the TikZ document to
    <name>.tikz.png, with `rasterizadores`' 'svg' and 'tikz' functions (see
    rasterizador_svg and rasterizador_tikz), and the ASCII image to
    <name>.ascii.png. Step 2 is skipped when `rasterizadores` is None.

    `solape` selects the splitting model:
      - False (default, "cut" mode): no node is shared between parts; the
        chain edge at each boundary is cut and drawn as a stub connector in
        both neighbouring images. --parts/--split-sizes count NODES.
      - True ("overlap" mode): consecutive parts instead share their
        boundary ("hinge") node, so every chain edge lands fully inside
        exactly one part — nothing is cut. This is how to get equal-sized
        parts with an exact edge count each (e.g. two parts of 2 edges from
        a 4-edge chain); --parts/--split-sizes count EDGES in this mode.
        `mostrar_conector` then toggles a "(also part N)" annotation on
        shared hinge nodes instead of a stub arrow.

    `mostrar_conector` controls only the visual connector hint in each part
    image (stub arrow in cut mode, hinge annotation in overlap mode) — the
    crossing/hinge data always ends up in the JSON manifest's "connections"
    list either way. The original diagram, being whole, has no hint.
    """
    os.makedirs(out_dir, exist_ok=True)
    story_id = dato.get('ID') or dato.get('foto_id') or 'story'
    prefix = prefix or story_id

    pos = _build_pos(dato)
    if not pos:
        raise ValueError("Story has no node coordinates ('original') — nothing to draw.")

    G, aristas_historia, ag_preg = analizar_historia(dato, pos)
    mapa = dato.get('node_mapping', {})
    etiquetar = (lambda n: n) if version == 'V1' else (lambda n: mapa.get(n, n))

    if num_parts == 0:
        # Only the original diagram: no chain to split.
        particiones, cut_edges, node_to_parts = [], [], None
    else:
        if len(ag_preg) < 2:
            raise ValueError("Could not find two question entities with known positions — can't determine a main chain.")

        try:
            chain = nx.shortest_path(G, ag_preg[0], ag_preg[1])
        except nx.NetworkXNoPath:
            raise ValueError(f"No path between question entities {ag_preg[0]} and {ag_preg[1]} in the story graph.")

        chunks = dividir_cadena(chain, num_parts, tam_manual=split_sizes, solape=solape)
        num_parts = len(chunks)

        if solape:
            node_to_parts = construir_particiones_solapadas(G, chunks, pos)
            particiones = [set() for _ in range(num_parts)]
            for n, partes in node_to_parts.items():
                for pp in partes:
                    particiones[pp].add(n)
            cut_edges = []
        else:
            node_to_part, cut_edges = construir_particiones(G, chunks, pos)
            particiones = [set() for _ in range(num_parts)]
            for n, pp in node_to_part.items():
                particiones[pp].add(n)
            node_to_parts = None

    manifest = {
        "story_id": story_id,
        "version": version,
        "variant": variante,
        "num_parts": num_parts,
        "split_mode": None if num_parts == 0 else "overlap" if solape else "cut",
        "parts": [],
        "connections": [],
    }

    def dibujar(nombre, *args, **kwargs):
        """Step 1 for one diagram: its SVG, TikZ and ASCII images, by format (None where drawing failed)."""
        imagenes = {}
        for img_format, ext in (('svg', 'svg'), ('tikz', 'tex'), ('ascii', 'txt')):
            archivo = f"{nombre}.{ext}"
            ok = dibujar_particion(*args, os.path.join(out_dir, archivo), img_format=img_format, **kwargs)
            imagenes[img_format] = archivo if ok else None
        return imagenes

    for p in range(num_parts):
        imagenes = dibujar(f"{prefix}_part{p+1}of{num_parts}",
                           dato, version, variante, p, num_parts, particiones[p], pos, aristas_historia,
                           cut_edges, mostrar_conector=mostrar_conector, shape=shape, node_to_parts=node_to_parts)
        manifest["parts"].append({
            "index": p,
            "images": imagenes,
            "nodes": sorted(particiones[p]),
        })

    # The full (unsplit) diagram: one part holding every node and story edge.
    manifest["original_images"] = dibujar(f"{prefix}_original",
                                          dato, version, variante, 0, 1, set(pos), pos, aristas_historia,
                                          [], mostrar_conector=False, shape=shape)

    # Step 2: a rasterised PNG copy of every SVG, TikZ and ASCII image.
    if rasterizadores is not None:
        pasos = (('svg', '.png', lambda origen, destino: rasterizadores['svg'](origen, destino, raster_dpi)),
                 ('tikz', '.tikz.png', lambda origen, destino: rasterizadores['tikz'](origen, destino, raster_dpi)),
                 ('ascii', '.ascii.png', rasterizar_ascii))
        for imagenes in [parte["images"] for parte in manifest["parts"]] + [manifest["original_images"]]:
            for img_format, sufijo, rasterizar in pasos:
                origen, destino = imagenes[img_format], None
                if origen:
                    destino = os.path.splitext(origen)[0] + sufijo
                    try:
                        rasterizar(os.path.join(out_dir, origen), os.path.join(out_dir, destino))
                    except Exception as e:
                        print(f"  ⚠️  Error rasterising {origen}: {e}")
                        destino = None
                imagenes[f"{img_format}_png"] = destino

    if solape:
        for i in range(num_parts - 1):
            hinge = chunks[i][-1]  # == chunks[i+1][0]
            manifest["connections"].append({
                "between_parts": [i, i + 1],
                "hinge_node": hinge, "hinge_label": etiquetar(hinge),
            })
    else:
        for i, (u, v) in enumerate(cut_edges):
            manifest["connections"].append({
                "from_part": i, "from_node": u, "from_label": etiquetar(u),
                "to_part": i + 1, "to_node": v, "to_label": etiquetar(v),
                "sentence": buscar_frase(dato, u, v),
            })

    ruta_manifest = os.path.join(out_dir, f"{prefix}_connections.json")
    with open(ruta_manifest, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return manifest

# ══════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════
def _cargar_registros(ruta_jsonl, ids_deseados=None, primero_n=None, quiere_shuffled=False, nhop=None):
    """
    Single pass over the jsonl file. Exactly one of `ids_deseados` (an ordered
    list of story IDs) or `primero_n` (an int) should be given.

    - ids_deseados: returns one record per requested ID, in the order given.
      Prefers the record matching `quiere_shuffled`; falls back to whatever
      copy of that ID is found if the preferred one doesn't exist. (`nhop` is
      ignored here — explicit IDs are taken as given.)
    - primero_n: returns the first N distinct story IDs encountered (in file
      order) whose 'shuffled' field matches `quiere_shuffled` and, if `nhop`
      is given, whose 'nhop' field equals it.
    """
    if ids_deseados is not None:
        pendientes  = set(ids_deseados)
        encontrados = {}
        respaldo    = {}
        with open(ruta_jsonl, 'r', encoding='utf-8') as f:
            for linea in f:
                if not pendientes:
                    break
                d = json.loads(linea)
                story_id = d.get('ID') or d.get('foto_id')
                if story_id not in pendientes:
                    continue
                respaldo.setdefault(story_id, d)
                if d.get('shuffled', False) == quiere_shuffled:
                    encontrados[story_id] = d
                    pendientes.discard(story_id)

        faltantes = [i for i in ids_deseados if i not in encontrados]
        no_hallados = [i for i in faltantes if i not in respaldo]
        if no_hallados:
            raise SystemExit(f"❌ No record with ID/foto_id in {no_hallados} found in {ruta_jsonl}")
        for story_id in faltantes:
            encontrados[story_id] = respaldo[story_id]
        return [encontrados[i] for i in ids_deseados]

    else:
        vistos, orden = {}, []
        with open(ruta_jsonl, 'r', encoding='utf-8') as f:
            for linea in f:
                d = json.loads(linea)
                if d.get('shuffled', False) != quiere_shuffled:
                    continue
                if nhop is not None and d.get('nhop') != nhop:
                    continue
                story_id = d.get('ID') or d.get('foto_id')
                if story_id is None or story_id in vistos:
                    continue
                vistos[story_id] = d
                orden.append(story_id)
                if len(orden) >= primero_n:
                    break
        if len(orden) < primero_n:
            filtro = f" with nhop={nhop}" if nhop is not None else ""
            print(f"  ⚠️  Only found {len(orden)} distinct stories{filtro} in {ruta_jsonl} (requested {primero_n}).")
        return [vistos[i] for i in orden]

def main():
    ap = argparse.ArgumentParser(
        description="Draw the full and partial (split-chain) diagrams of one or more decompSR stories, "
                    "as SVG, TikZ and ASCII images, and rasterise each to a PNG."
    )
    ap.add_argument('--jsonl', required=True, help="Path to a decompSR solo-texto jsonl file.")

    seleccion = ap.add_mutually_exclusive_group(required=True)
    seleccion.add_argument('--ids', help="Comma-separated 'ID'/'foto_id' values to draw, e.g. 'xPxTfatd,caBCjmv4'.")
    seleccion.add_argument('--first-n', type=int, help="Draw the first N distinct stories found in the jsonl file.")

    ap.add_argument('--nhops', type=int, default=None,
                    help="Only consider stories with this 'nhop' value. Only usable together with --first-n.")
    ap.add_argument('--parts', type=int, default=2, help="Number of partial diagrams per story (default 2).")
    ap.add_argument('--original-only', action='store_true',
                    help="Don't split the diagram: draw only the full one, diagram_original "
                         "(--parts, --split-sizes and --split-mode are ignored).")
    ap.add_argument('--split-sizes', default=None,
                    help="Comma-separated counts per part, overriding --parts, e.g. '2,3,2' — chain NODES per "
                         "part in --split-mode cut, chain EDGES per part in --split-mode overlap. "
                         "Applied to every selected story; a story whose chain length doesn't match is skipped.")
    ap.add_argument('--split-mode', choices=['cut', 'overlap'], default='cut',
                    help="'cut' (default): no node is shared between parts; the chain edge at each boundary is "
                         "cut and drawn as a stub connector. --parts/--split-sizes count nodes. "
                         "'overlap': consecutive parts instead share their boundary ('hinge') node, so every "
                         "edge lands fully inside exactly one part and parts can be made equal-sized with an "
                         "exact edge count each. --parts/--split-sizes count edges in this mode.")
    ap.add_argument('--version', choices=['V1', 'V2', 'V3'], default='V1',
                    help="Label scheme: V1 = raw names, V2/V3 = mapped numbers (needs a jsonl with 'node_mapping').")
    ap.add_argument('--variant', choices=['TODO', 'SIN-FLECHA-AZUL', 'NARANJA'], default='TODO',
                    help="Node-coloring variant (same meaning as in code.py).")
    ap.add_argument('--shape', choices=['circle', 'square', 'blob', 'none'], default='circle',
                    help="Node marker shape (default: circle). 'none' draws no marker, just the label.")
    ap.add_argument('--raster-dpi', type=int, default=RASTER_DPI,
                    help=f"Resolution the SVG and TikZ images are rasterised at (default {RASTER_DPI}).")
    ap.add_argument('--no-raster', action='store_true',
                    help="Skip step 2: draw only the SVG, TikZ and ASCII images, no rasterised PNG copies.")
    ap.add_argument('--shuffled', action='store_true', help="Use the shuffled=True copy of each record instead.")
    ap.add_argument('--hide-connector-hint', action='store_true',
                    help="Don't draw the connector hint in each image — the dashed stub arrow in --split-mode "
                         "cut, or the '(also part N)' hinge annotation in --split-mode overlap. The crossing/"
                         "hinge data is still recorded in the connections.json manifest either way.")
    ap.add_argument('--out-dir', default=None,
                    help="Root output directory; one subfolder per story ID is created inside it "
                         "(default: ./partial-diagrams next to the jsonl).")
    args = ap.parse_args()

    split_sizes = [int(x) for x in args.split_sizes.split(',')] if args.split_sizes else None
    out_root = args.out_dir or os.path.join(os.path.dirname(os.path.abspath(args.jsonl)), "partial-diagrams")

    rasterizadores = None
    if not args.no_raster:
        try:
            rasterizadores = {'svg': rasterizador_svg(), 'tikz': rasterizador_tikz()}
        except RuntimeError as e:
            raise SystemExit(f"❌ {e}")

    if args.ids:
        if args.nhops is not None:
            raise SystemExit("❌ --nhops only applies together with --first-n, not --ids.")
        ids_deseados = [s.strip() for s in args.ids.split(',') if s.strip()]
        registros = _cargar_registros(args.jsonl, ids_deseados=ids_deseados, quiere_shuffled=args.shuffled)
    else:
        if args.first_n < 1:
            raise SystemExit("❌ --first-n must be >= 1.")
        registros = _cargar_registros(args.jsonl, primero_n=args.first_n, quiere_shuffled=args.shuffled, nhop=args.nhops)

    exitosos, fallidos, sin_tikz = [], [], []
    for dato in registros:
        story_id = dato.get('ID') or dato.get('foto_id')
        out_dir  = os.path.join(out_root, story_id)
        try:
            manifest = dibujar_diagramas(
                dato, args.version, args.variant, 0 if args.original_only else args.parts, out_dir,
                split_sizes=split_sizes, prefix="diagram",
                mostrar_conector=not args.hide_connector_hint,
                shape=args.shape, solape=(args.split_mode == 'overlap'),
                rasterizadores=rasterizadores, raster_dpi=args.raster_dpi,
            )
        except ValueError as e:
            print(f"❌ {story_id}: {e}")
            fallidos.append(story_id)
            continue
        # A story whose images weren't all drawn and rasterised (see the
        # warnings above) counts as failed too — except for a TikZ image
        # pdflatex couldn't rasterise: that PNG is skipped (its "tikz_png" is
        # null in the manifest) and the story's other images are kept.
        todas = [parte["images"] for parte in manifest["parts"]] + [manifest["original_images"]]
        if not all(all(v for k, v in imagenes.items() if k != 'tikz_png') for imagenes in todas):
            print(f"❌ {story_id}: some of its images couldn't be drawn or rasterised → {out_dir}/")
            fallidos.append(story_id)
            continue
        exitosos.append(story_id)
        if rasterizadores is not None and not all(imagenes['tikz_png'] for imagenes in todas):
            sin_tikz.append(story_id)
            print(f"⏭️  {story_id}: {manifest['num_parts']} parts → {out_dir}/ (TikZ PNG skipped)")
        else:
            print(f"✅ {story_id}: {manifest['num_parts']} parts → {out_dir}/")

    print(f"\nDone: {len(exitosos)} succeeded, {len(fallidos)} failed"
          + (f" ({', '.join(fallidos)})" if fallidos else "")
          + (f"; {len(sin_tikz)} without a TikZ PNG ({', '.join(sin_tikz)})" if sin_tikz else "")
          + f". Output under {out_root}/")
    return 1 if fallidos else 0

if __name__ == "__main__":
    sys.exit(main())
