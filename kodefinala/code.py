"""
DATOS-whatihavedone.py
─────────────────────────────
COMPLETE local pipeline. Execute from inside the DATOS/ directory.
You only need: DecompSR-78E2.zip + this script.

IMPORTANT: Delete and recreate everything from scratch in each execution.

Steps:
  0. Clean everything (folders, jsonls) except the zip and the script.
  1. Unzip DecompSR-78E2.zip → data/raw/qa/
  2. Generate V1/V2/V3 text-only (21632 lines each).
  3. Draw ALL photos (10816 × 3 variants × 3 versions = 97344 photos).
  4. Consolidate text+photo: *-21632.jsonl + *-10400-solo-test.jsonl
     for each version × variant (18 files in total).

ORDER WITHIN EACH FILE:
  1. clean=True  → clean=False
  2. k in alphabetical order: 1, 10, 100, 2, 20, 3, 4, 5, 50, 6, 7, 8, 9
  3. test → train → valid
  4. all shuffled=False → all shuffled=True
"""

import os, sys, json, re, zipfile, shutil
import networkx as nx
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ══════════════════════════════════════════════════════════
# 0. BASE PATHS
# ══════════════════════════════════════════════════════════
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ZIP_PATH = os.path.join(BASE_DIR, "DecompSR-78E2.zip")
RAW_QA   = os.path.join(BASE_DIR, "data", "raw", "qa")

DIR_V1 = os.path.join(BASE_DIR, "NOMBRES-EXACTOS")
DIR_V2 = os.path.join(BASE_DIR, "DICCIONARIO-DE-NOMBRES-MAPEADO-A-NUMEROS")
DIR_V3 = os.path.join(BASE_DIR, "MAPEAR-NOMBRE-A-NUMEROS-EN-CADA-HISTORIA")

JSONL_V1 = os.path.join(DIR_V1, "dataset-nombres-exactos-solo-texto-21632.jsonl")
JSONL_V2 = os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-solo-texto-21632.jsonl")
JSONL_V3 = os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-solo-texto-21632.jsonl")

JSONL_V1_TEST = os.path.join(DIR_V1, "dataset-nombres-exactos-solo-texto-10400-solo-test.jsonl")
JSONL_V2_TEST = os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-solo-texto-10400-solo-test.jsonl")
JSONL_V3_TEST = os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-solo-texto-10400-solo-test.jsonl")

FOTOS = {
    "V1": {
        "TODO":            os.path.join(DIR_V1, "FOTOS-NOMBRES-EXACTOS-TODO"),
        "SIN-FLECHA-AZUL": os.path.join(DIR_V1, "FOTOS-NOMBRES-EXACTOS-SIN-FLECHA-AZUL"),
        "NARANJA":         os.path.join(DIR_V1, "FOTOS-NOMBRES-EXACTOS-NARANJA"),
    },
    "V2": {
        "TODO":            os.path.join(DIR_V2, "FOTOS-DICCIONARIO-DE-NOMBRES-MAPEADO-A-NUMEROS-TODO"),
        "SIN-FLECHA-AZUL": os.path.join(DIR_V2, "FOTOS-DICCIONARIO-DE-NOMBRES-MAPEADO-A-NUMEROS-SIN-FLECHA-AZUL"),
        "NARANJA":         os.path.join(DIR_V2, "FOTOS-DICCIONARIO-DE-NOMBRES-MAPEADO-A-NUMEROS-NARANJA"),
    },
    "V3": {
        "TODO":            os.path.join(DIR_V3, "FOTOS-MAPEAR-NOMBRE-A-NUMEROS-EN-CADA-HISTORIA-TODO"),
        "SIN-FLECHA-AZUL": os.path.join(DIR_V3, "FOTOS-MAPEAR-NOMBRE-A-NUMEROS-EN-CADA-HISTORIA-SIN-FLECHA-AZUL"),
        "NARANJA":         os.path.join(DIR_V3, "FOTOS-MAPEAR-NOMBRE-A-NUMEROS-EN-CADA-HISTORIA-NARANJA"),
    },
}

JSONL_TEXTOFOTO = {
    ("V1", "TODO"): (
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-todo-21632.jsonl"),
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-todo-10400-solo-test.jsonl"),
    ),
    ("V1", "SIN-FLECHA-AZUL"): (
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-sin-flecha-azul-21632.jsonl"),
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-sin-flecha-azul-10400-solo-test.jsonl"),
    ),
    ("V1", "NARANJA"): (
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-naranja-21632.jsonl"),
        os.path.join(DIR_V1, "dataset-nombres-exactos-texto-y-foto-naranja-10400-solo-test.jsonl"),
    ),
    ("V2", "TODO"): (
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-todo-21632.jsonl"),
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-todo-10400-solo-test.jsonl"),
    ),
    ("V2", "SIN-FLECHA-AZUL"): (
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-sin-flecha-azul-21632.jsonl"),
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-sin-flecha-azul-10400-solo-test.jsonl"),
    ),
    ("V2", "NARANJA"): (
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-naranja-21632.jsonl"),
        os.path.join(DIR_V2, "dataset-diccionario-de-nombres-mapeado-a-numeros-texto-y-foto-naranja-10400-solo-test.jsonl"),
    ),
    ("V3", "TODO"): (
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-todo-21632.jsonl"),
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-todo-10400-solo-test.jsonl"),
    ),
    ("V3", "SIN-FLECHA-AZUL"): (
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-sin-flecha-azul-21632.jsonl"),
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-sin-flecha-azul-10400-solo-test.jsonl"),
    ),
    ("V3", "NARANJA"): (
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-naranja-21632.jsonl"),
        os.path.join(DIR_V3, "dataset-mapear-nombre-a-numeros-en-cada-historia-texto-y-foto-naranja-10400-solo-test.jsonl"),
    ),
}

JSONL_POR_VERSION      = {"V1": JSONL_V1, "V2": JSONL_V2, "V3": JSONL_V3}
JSONL_POR_VERSION_TEST = {"V1": JSONL_V1_TEST, "V2": JSONL_V2_TEST, "V3": JSONL_V3_TEST}
NIVELES_K          = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 50, 100]
SPLITS             = ["test", "train", "valid"]
CONDICIONES        = ["clean", "noise"]
ORDEN_K_ALFABETICO = [1, 10, 100, 2, 20, 3, 4, 5, 50, 6, 7, 8, 9]
VARIANTES          = ["TODO", "SIN-FLECHA-AZUL", "NARANJA"]

# ══════════════════════════════════════════════════════════
# STEP 0. CLEAN EVERYTHING AND RECREATE STRUCTURE
# ══════════════════════════════════════════════════════════
def step0_limpiar_y_crear():
    print("\n🧹 [0/4] Limpiando y recreando estructura de carpetas...")

    for d in [DIR_V1, DIR_V2, DIR_V3]:
        if os.path.exists(d):
            shutil.rmtree(d)
            print(f"  🗑️  Borrado: {os.path.basename(d)}/")

    data_dir = os.path.join(BASE_DIR, "data")
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        print(f"  🗑️  Borrado: data/")

    for dir_v, fotos_v in [(DIR_V1, FOTOS["V1"]),
                            (DIR_V2, FOTOS["V2"]),
                            (DIR_V3, FOTOS["V3"])]:
        os.makedirs(dir_v, exist_ok=True)
        for carpeta_fotos in fotos_v.values():
            os.makedirs(carpeta_fotos, exist_ok=True)

    print("  ✅ Estructura creada limpia.")

# ══════════════════════════════════════════════════════════
# STEP 1. UNZIP DATASET
# ══════════════════════════════════════════════════════════
def step1_unzip():
    print("\n📦 [1/4] Descomprimiendo DecompSR-78E2.zip ...")
    if not os.path.exists(ZIP_PATH):
        print(f"  ❌ No encuentro el zip en: {ZIP_PATH}")
        sys.exit(1)

    with zipfile.ZipFile(ZIP_PATH, 'r') as z:
        z.extractall(BASE_DIR)
    print("  ✅ Descompresión completada.")

# ══════════════════════════════════════════════════════════
# STEP 2. GENERATE V1 / V2 / V3 TEXT-ONLY DATASETS
# ══════════════════════════════════════════════════════════
def reemplazar_con_numero(texto, mapeo):
    # Sort keys by length descending to prevent partial replacements of substrings
    for k in sorted(mapeo.keys(), key=len, reverse=True):
        texto = re.sub(rf'\b{k}\b', f"{k}({mapeo[k]})", texto)
    return texto

def step2_generar_v1():
    """
    Guaranteed order:
      clean → noise
      k in ORDEN_K_ALFABETICO
      test → train → valid
      all shuffled=False → all shuffled=True   (within each k+split block)

    Added fields: 'foto_id', 'split', 'shuffled'
    """
    print("\n📝 [2/4] Generando V1 solo-texto (21632 líneas)...")
    contador      = 0
    contador_test = 0
    with open(JSONL_V1, 'w', encoding='utf-8') as f_out, \
         open(JSONL_V1_TEST, 'w', encoding='utf-8') as f_test:
        for cond in CONDICIONES:                     # 1. clean → noise
            print(f"  📂 Bloque {cond.upper()}...")
            for k in ORDEN_K_ALFABETICO:             # 2. alphabetical k
                for split in SPLITS:                 # 3. test → train → valid
                    archivo_no = os.path.join(RAW_QA, cond, f"qa{k}_{split}_no_shuffle.jsonl")
                    archivo_sh = os.path.join(RAW_QA, cond, f"qa{k}_{split}_shuffle.jsonl")

                    if not (os.path.exists(archivo_no) and os.path.exists(archivo_sh)):
                        print(f"    ⚠️  No encontrado: qa{k}_{split} en {cond}")
                        continue

                    no_shuffle_entries = []
                    shuffle_entries    = []
                    with open(archivo_no, 'r') as f1, open(archivo_sh, 'r') as f2:
                        for l1, l2 in zip(f1, f2):
                            d1 = json.loads(l1)
                            d2 = json.loads(l2)
                            id_foto = d1['ID']
                            # Add trackable metadata to dictionaries
                            d1['foto_id']  = id_foto
                            d1['split']    = split
                            d1['shuffled'] = False
                            d2['foto_id']  = id_foto
                            d2['split']    = split
                            d2['shuffled'] = True
                            no_shuffle_entries.append(d1)
                            shuffle_entries.append(d2)

                    # 4. write all no_shuffle first, then all shuffle
                    for d in no_shuffle_entries + shuffle_entries:
                        f_out.write(json.dumps(d) + '\n')
                        contador += 1
                        if split == 'test':
                            f_test.write(json.dumps(d) + '\n')
                            contador_test += 1

    print(f"  ✅ V1 generado: {contador} líneas, {contador_test} solo-test.")


def step2_generar_v2_v3():
    """
    Reads V1 line by line and generates V2 and V3 preserving EXACTLY the same order.
    No order changes happen here: the correct order is strictly inherited from V1.
    """
    print("\n🧠 [2/4] Generando V2 y V3 solo-texto...")

    # Global dictionary for V2 (maps absolute names across the whole dataset)
    dicc_glob = {}
    c_glob = 1
    print("  🔍 Construyendo diccionario global V2...")
    with open(JSONL_V1, 'r', encoding='utf-8') as f:
        for linea in f:
            d = json.loads(linea)
            # Find all unique agents (e.g., X123) in text and question
            for ag in sorted(set(re.findall(r'\bX[A-Z0-9]+\b', d['data'] + " " + d['question']))):
                if ag not in dicc_glob:
                    dicc_glob[ag] = str(c_glob); c_glob += 1

    print("  🔄 Procesando 21632 registros...")
    with open(JSONL_V1, 'r', encoding='utf-8') as f_in, \
         open(JSONL_V2, 'w', encoding='utf-8') as f_v2, \
         open(JSONL_V3, 'w', encoding='utf-8') as f_v3, \
         open(JSONL_V2_TEST, 'w', encoding='utf-8') as f_v2t, \
         open(JSONL_V3_TEST, 'w', encoding='utf-8') as f_v3t:

        for i, linea in enumerate(f_in):
            d = json.loads(linea)
            agentes_l = sorted(set(re.findall(r'\bX[A-Z0-9]+\b', d['data'] + " " + d['question'])))

            # --- V2 Processing ---
            d_v2 = d.copy()
            mapeo_v2 = {ag: dicc_glob[ag] for ag in agentes_l if ag in dicc_glob}
            d_v2['data']         = reemplazar_con_numero(d_v2['data'], mapeo_v2)
            d_v2['question']     = reemplazar_con_numero(d_v2['question'], mapeo_v2)
            d_v2['node_mapping'] = mapeo_v2
            f_v2.write(json.dumps(d_v2) + '\n')
            if d.get('split') == 'test':
                f_v2t.write(json.dumps(d_v2) + '\n')

            # --- V3 Processing (Local mapping per story) ---
            d_v3 = d.copy()
            mapeo_v3 = {}
            ag_preg = re.findall(r'\bX[A-Z0-9]+\b', d['question'])

            nodos_visuales = set()
            # Extract nodes that have actual coordinates defined in the 'original' structure
            for n, c in d.get('original', {}).items():
                if isinstance(c, list) and len(c) == 2: nodos_visuales.add(n)

            # Extract additional visual nodes introduced by noise
            if not d.get('clean', True):
                for n, c in d.get('supporting_noise', {}).items():
                    if isinstance(c, list) and len(c) == 2: nodos_visuales.add(n)
                for d_name in ['disconnected_noise', 'irrelevant_noise']:
                    for rel in d.get(d_name, {}).keys():
                        p = rel.split(':')
                        if len(p) == 2:
                            na, nb = p[0], p[1]
                            if nb in nodos_visuales and na not in nodos_visuales: nodos_visuales.add(na)
                            elif na in nodos_visuales and nb not in nodos_visuales: nodos_visuales.add(nb)

            # Build a graph to find the shortest path related to the question
            if len(ag_preg) >= 2:
                G_t = nx.Graph()
                for frase in d['data'].strip().split('\n'):
                    ents = re.findall(r'\bX[A-Z0-9]+\b', frase)
                    if len(ents) >= 2: G_t.add_edge(ents[0], ents[1])
                try:
                    camino = nx.shortest_path(G_t, ag_preg[0], ag_preg[1])
                    for idx, n in enumerate(camino): mapeo_v3[n] = str(idx + 1)
                except Exception:
                    pass

            c_v3 = len(mapeo_v3) + 1
            # Map the remaining visual nodes first
            for ag in sorted(nodos_visuales):
                if ag not in mapeo_v3 and ag in agentes_l:
                    mapeo_v3[ag] = str(c_v3); c_v3 += 1
            # Map any leftover textual agents
            for ag in agentes_l:
                if ag not in mapeo_v3:
                    mapeo_v3[ag] = str(c_v3); c_v3 += 1

            d_v3['data']         = reemplazar_con_numero(d_v3['data'], mapeo_v3)
            d_v3['question']     = reemplazar_con_numero(d_v3['question'], mapeo_v3)
            d_v3['node_mapping'] = mapeo_v3
            f_v3.write(json.dumps(d_v3) + '\n')
            if d.get('split') == 'test':
                f_v3t.write(json.dumps(d_v3) + '\n')

            if (i + 1) % 2000 == 0:
                print(f"    → {i+1} registros procesados...")

    print(f"  ✅ V2 → {os.path.basename(JSONL_V2)} + solo-test")
    print(f"  ✅ V3 → {os.path.basename(JSONL_V3)} + solo-test")

# ══════════════════════════════════════════════════════════
# STEP 3. DRAW ALL PHOTOS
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
    """
    Given a starting point (xi, yi) and a desired direction (dx, dy), 
    finds the nearest free spot avoiding node overlap.
    """
    p0 = (xi+dx, yi+dy)
    if p0 not in pos_dict.values(): return p0
    # Search in expanding waves (m) to find a clear coordinate
    for m in range(1, 6):
        for p in [(xi+dx*m-dy*m, yi+dy*m+dx*m),
                  (xi+dx*m+dy*m, yi+dy*m-dx*m),
                  (xi+dx*(m+1),  yi+dy*(m+1))]:
            if p not in pos_dict.values(): return p
    # Fallback to prevent infinite loops
    return (xi+dx+1, yi+dy+1)

def _build_pos(dato):
    """
    Constructs the absolute layout (x, y) coordinates for all graph nodes.
    Integrates clean layout data and dynamically calculates noisy nodes.
    """
    pos = {}
    # 1. Base (Clean) Coordinates
    for nodo, coords in dato.get('original', {}).items():
        if isinstance(coords, list) and len(coords) == 2:
            pos[nodo] = (coords[0], coords[1])
            
    # 2. Noise Adjustments (If not clean)
    if not dato.get('clean', True):
        # Additional supporting noise coordinates
        for nodo, coords in dato.get('supporting_noise', {}).items():
            if isinstance(coords, list) and len(coords) == 2:
                pos[nodo] = (coords[0], coords[1])
                
        # Resolve dynamic spatial relationships for irrelevant/disconnected noise
        for dict_name in ['disconnected_noise', 'irrelevant_noise']:
            for rel, direccion in dato.get(dict_name, {}).items():
                partes = rel.split(':')
                if len(partes) == 2:
                    na, nb = partes
                    dx, dy = obtener_offset(direccion)
                    # If nb exists but na doesn't, project na relative to nb
                    if nb in pos and na not in pos:
                        pos[na] = proyectar_sin_colision(pos, pos[nb][0], pos[nb][1], dx, dy)
                    # If na exists but nb doesn't, reverse project nb relative to na
                    elif na in pos and nb not in pos:
                        pos[nb] = proyectar_sin_colision(pos, pos[na][0], pos[na][1], -dx, -dy)
    return pos

def _tamanios(k, es_clean): # tamaños means sizes in spanish
    """
    Determines graph aesthetic parameters based on graph complexity (k).
    Returns: (node_size, font_size, edge_width, figsize)
    """
    if k <= 5:  return 2200, 9, 2, (6,6)
    if k <= 8:  return (2200,9,2,(6,6))   if es_clean else (1500,9,2,(7,7))
    if k <= 10: return (1800,9,2,(7,7))   if es_clean else (1500,9,2,(7,7))
    if k <= 20: return (1500,9,1.5,(7,7)) if es_clean else (1200,8,1.5,(9,9))
    if k == 50: return (550,8,1,(8,8))    if es_clean else (470,7.3,1,(12,12))
    return (550,9.5,0.8,(16,16)) if es_clean else (420,9,0.6,(22,22))

def _dibujar(dato, version, variante, ruta_guardado):
    """
    Core rendering function using NetworkX and Matplotlib.
    Generates the final PNG graph.
    """
    pos = _build_pos(dato)
    if not pos: return False

    k        = dato.get('nhop', 1)
    es_clean = dato.get('clean', True)
    node_size, font_size, edge_w, figsize = _tamanios(k, es_clean)

    G = nx.DiGraph()
    G.add_nodes_from(pos.keys())

    aristas_historia = []
    # Strip mapping numbers like '(12)' to find pure edge relationships
    texto_limpio = re.sub(r'\(\d+\)', '', dato.get('data', ''))
    for frase in texto_limpio.strip().split('\n'):
        ents = re.findall(r'\bX[A-Z0-9]+\b', frase)
        if len(ents) >= 2 and ents[0] in pos and ents[1] in pos:
            aristas_historia.append((ents[0], ents[1]))
            G.add_edge(ents[0], ents[1])

    # Determine which nodes are queried to highlight them
    pregunta_limpia = re.sub(r'\(\d+\)', '', dato.get('question', ''))
    ag_preg = [ag for ag in re.findall(r'\bX[A-Z0-9]+\b', pregunta_limpia) if ag in pos]

    # Node coloring logic
    if variante == 'NARANJA':
        colores = ['#FF9F00' for _ in G.nodes()]
    else:
        # Default: Queried nodes are Blue, rest are Orange
        colores = ['#1F77B4' if n in ag_preg else '#FF9F00' for n in G.nodes()]

    # Label assignment based on version
    if version == 'V1':
        etiquetas = {n: n for n in G.nodes()}
        font_size = max(3, font_size - 1)
    else:
        mapa      = dato.get('node_mapping', {})
        etiquetas = {n: mapa.get(n, n) for n in G.nodes()}

    try:
        fig, ax = plt.subplots(figsize=figsize)
        xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
        margin = 0.5
        # Set spatial limits to ensure the graph isn't cut off
        ax.set_xlim(min(xs)-margin, max(xs)+margin)
        ax.set_ylim(min(ys)-margin, max(ys)+margin)
        ax.set_aspect('equal', adjustable='datalim')

        # Draw nodes and labels
        nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colores,
                               node_size=node_size, edgecolors='white', linewidths=edge_w)
        nx.draw_networkx_labels(G, pos, labels=etiquetas, ax=ax,
                                font_color='black', font_weight='bold', font_size=font_size)
        
        # Draw base edges (without arrows)
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=aristas_historia,
                               edge_color='#FF8C00', width=edge_w, arrows=False)

        # Draw specific queried relationship (Blue Arrow) for 'TODO' variant
        if variante == 'TODO' and len(ag_preg) >= 2:
            n1, n2 = ag_preg[0], ag_preg[1]
            # Ensure the arrow points in the correct directional flow of the graph
            try:    u, v = (n1,n2) if nx.has_path(G,n1,n2) else (n2,n1)
            except: u, v = n1, n2
            
            if u in pos and v in pos:
                nx.draw_networkx_edges(G, pos, ax=ax, edgelist=[(u,v)],
                                       edge_color='#1F77B4', width=edge_w+1.5,
                                       style='--', arrows=True, arrowstyle='-|>',
                                       arrowsize=max(8, node_size//30),
                                       connectionstyle="arc3,rad=0.2")

        plt.axis('off')
        plt.savefig(ruta_guardado, bbox_inches='tight', pad_inches=0.5, dpi=120)
        return True
    except Exception:
        return False
    finally:
        # Crucial to prevent memory leaks when rendering thousands of images
        plt.close('all')

def step3_dibujar_fotos():
    """
    Skips shuffled=True entries because they logically share the same image 
    with their no_shuffle counterpart. 
    Previously detected by even/odd index (fragile); now uses the robust 'shuffled' field.
    """
    print("\n🎨 [3/4] Dibujando todas las fotos...")
    print("         (10816 × 3 variantes × 3 versiones = 97344 fotos)")

    for v_name, ruta_jsonl in JSONL_POR_VERSION.items():
        for variante in VARIANTES:
            carpeta         = FOTOS[v_name][variante]
            fotos_generadas = 0

            print(f"\n  🚀 {v_name} / {variante}")
            with open(ruta_jsonl, 'r', encoding='utf-8') as f:
                for linea in f:
                    dato = json.loads(linea)

                    # Skip shuffled=True: they share the photo with their no_shuffle pair ← FIX
                    if dato.get('shuffled', False):
                        continue

                    k    = dato.get('nhop', 1)
                    cond = "clean" if dato.get('clean', True) else "noise"

                    nombre_f = f"k{k}_{cond}_{dato['foto_id']}.png"
                    ruta_img = os.path.join(carpeta, nombre_f)

                    _dibujar(dato, v_name, variante, ruta_img)
                    fotos_generadas += 1

                    if fotos_generadas % 500 == 0:
                        print(f"    → {fotos_generadas} fotos generadas...")

            print(f"  ✅ {v_name}/{variante}: {fotos_generadas} fotos generadas.")

# ══════════════════════════════════════════════════════════
# STEP 4. CONSOLIDATE TEXT+PHOTO
# ══════════════════════════════════════════════════════════
def _consolidar(v_name, variante, ruta_jsonl, carpeta_fotos, f_out_21632, f_out_test):
    """
    Guaranteed output order:
      clean → noise
      k in ORDEN_K_ALFABETICO
      test → train → valid
      all shuffled=False → all shuffled=True
    
    Uses 'split' and 'shuffled' metadata added during step2_generar_v1.
    Does not sort by index; relies purely on the dictionary metadata.
    """
    # Group by (cond, k, split) holding two separate lists: [no_shuffle], [shuffle]
    grupos = {}   # (cond, k, split) -> {'no': [], 'sh': []}

    with open(ruta_jsonl, 'r', encoding='utf-8') as fin:
        for linea in fin:
            d    = json.loads(linea)
            cond  = "clean" if d.get('clean', True) else "noise"
            k     = d.get('nhop', 1)
            split = d.get('split', 'test')

            nombre_foto   = f"k{k}_{cond}_{d.get('foto_id')}.png"
            ruta_absoluta = os.path.join(carpeta_fotos, nombre_foto)
            d["diagram_path"] = ruta_absoluta if os.path.exists(ruta_absoluta) else "FOTO_NO_ENCONTRADA"

            clave = (cond, k, split)
            if clave not in grupos:
                grupos[clave] = {'no': [], 'sh': []}

            if d.get('shuffled', False):
                grupos[clave]['sh'].append(d)
            else:
                grupos[clave]['no'].append(d)

    # Write output matching the enforced hierarchy
    total_lineas = 0
    total_test   = 0

    with open(f_out_21632, 'w', encoding='utf-8') as f_full, \
         open(f_out_test,  'w', encoding='utf-8') as f_t:

        for cond in CONDICIONES:                      # 1. clean → noise
            for k in ORDEN_K_ALFABETICO:              # 2. k alphabetical
                for split in SPLITS:                  # 3. test → train → valid
                    clave = (cond, k, split)
                    if clave not in grupos:
                        continue

                    # 4. all no_shuffle → all shuffle
                    for d in grupos[clave]['no']:
                        f_full.write(json.dumps(d) + '\n')
                        total_lineas += 1
                        if split == 'test':
                            f_t.write(json.dumps(d) + '\n')
                            total_test += 1

                    for d in grupos[clave]['sh']:
                        f_full.write(json.dumps(d) + '\n')
                        total_lineas += 1
                        if split == 'test':
                            f_t.write(json.dumps(d) + '\n')
                            total_test += 1

    return total_lineas, total_test


def step4_consolidar():
    print("\n🔗 [4/4] Consolidando texto+foto (18 ficheros)...")

    for v_name, ruta_jsonl in JSONL_POR_VERSION.items():
        for variante in VARIANTES:
            f_out_21632, f_out_test = JSONL_TEXTOFOTO[(v_name, variante)]
            carpeta_fotos           = FOTOS[v_name][variante]

            total, total_test = _consolidar(
                v_name, variante, ruta_jsonl,
                carpeta_fotos, f_out_21632, f_out_test
            )
            print(f"  ✅ {v_name}/{variante}: {total} líneas totales, {total_test} en solo-test.")

# ══════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 60)
    print("  PIPELINE COMPLETO DATOS — whatihavedone")
    print("=" * 60)

    step0_limpiar_y_crear()
    step1_unzip()
    step2_generar_v1()
    step2_generar_v2_v3()
    step3_dibujar_fotos()
    step4_consolidar()

    print("\n" + "=" * 60)
    print("  ✅ PIPELINE COMPLETADO")
    print(f"  📁 Outputs en: {BASE_DIR}")
    print("=" * 60)