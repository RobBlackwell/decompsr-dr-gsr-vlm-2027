"""
generate_64hop_samples.py
─────────────────────────────
Generate N standalone 64-hop DecompSR instances (default N=10) and run them
through the SAME text (V1/V2/V3) + diagram pipeline as code.py — WITHOUT
touching or regenerating the existing 21632-line dataset built from
DecompSR-78E2.zip (that dataset only has k in {1,2,3,4,5,6,7,8,9,10,20,50,100}).

Reuses:
  - generate_one_story()      from src/qa/parameterized_step_game_8relation_equal_prop.py
  - reemplazar_con_numero(),  _dibujar()   from code.py

Each of the N instances yields the same 4 raw records the original generator
produces for one story: clean/no_shuffle, clean/shuffle, noise/no_shuffle,
noise/shuffle (shuffle only reorders the sentence lines; the diagram and
node_mapping are shared with the no_shuffle counterpart via 'foto_id').

Usage:
    cd kodefinala
    python generate_64hop_samples.py --seed 143 --n 10

Output (kodefinala/HOP64-SAMPLES/), all fresh — the folder is wiped and
recreated on every run:
  raw/clean/qa64_test_no_shuffle.jsonl, qa64_test_shuffle.jsonl
  raw/noise/qa64_test_no_shuffle.jsonl, qa64_test_shuffle.jsonl
  V{1,2,3}/dataset-v{1,2,3}-solo-texto.jsonl                (4N lines, text-only)
  V{1,2,3}/FOTOS-{TODO,SIN-FLECHA-AZUL,NARANJA}/*.png       (2N photos each)
  V{1,2,3}/dataset-v{1,2,3}-texto-y-foto-{todo,sin-flecha-azul,naranja}.jsonl
With --text-only, only raw/ and the solo-texto files are written.
"""

import argparse
import json
import os
import random
import re
import shutil
import string
import sys

import numpy as np
import networkx as nx

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, "src", "qa"))
sys.path.insert(0, BASE_DIR)

from parameterized_step_game_8relation_equal_prop import generate_one_story  # noqa: E402
import code as pipeline  # noqa: E402  -- reuses reemplazar_con_numero() and _dibujar()

VARIANTES = ["TODO", "SIN-FLECHA-AZUL", "NARANJA"]
VERSIONES = ["V1", "V2", "V3"]
ID_LEN = 8


def random_id():
    return "".join(random.choices(string.ascii_letters + string.digits, k=ID_LEN))


def render_story(lines):
    return "".join(f"{i + 1} {line}\n" for i, line in enumerate(lines))


def generate_instance(nhop, max_attempts=50):
    """Runs generate_one_story() until it yields a usable story, then builds
    the 4 raw records (clean/noise x no_shuffle/shuffle) exactly as the
    original generator does for one test example."""
    for _ in range(max_attempts):
        (story, q, a, noise_node_num, original,
         supporting_noise, disconnected_noise, irrelevant_noise) = generate_one_story(nhop, noise=True)
        if not story or not q or not a:
            continue

        clean_story = story[:nhop].copy()

        clean_no = {
            "ID": random_id(), "data": render_story(clean_story), "question": q,
            "answer": a, "original": original, "nhop": nhop,
            "clean": True, "shuffled": False,
        }

        shuffled_clean = clean_story.copy()
        random.shuffle(shuffled_clean)
        clean_sh = {
            "ID": random_id(), "data": render_story(shuffled_clean), "question": q,
            "answer": a, "original": original, "nhop": nhop,
            "clean": True, "shuffled": True,
        }

        noise_no = {
            "ID": random_id(), "data": render_story(story), "question": q,
            "answer": a, "original": original,
            "supporting_noise": supporting_noise,
            "disconnected_noise": disconnected_noise,
            "irrelevant_noise": irrelevant_noise,
            "nhop": nhop, "clean": False, "shuffled": False,
        }

        shuffled_noise = story.copy()
        random.shuffle(shuffled_noise)
        noise_sh = {
            "ID": random_id(), "data": render_story(shuffled_noise), "question": q,
            "answer": a, "original": original,
            "supporting_noise": supporting_noise,
            "disconnected_noise": disconnected_noise,
            "irrelevant_noise": irrelevant_noise,
            "nhop": nhop, "clean": False, "shuffled": True,
        }

        return clean_no, clean_sh, noise_no, noise_sh

    raise RuntimeError(f"Could not generate a valid {nhop}-hop story after {max_attempts} attempts")


def build_v2(d, dicc_glob):
    d_v2 = dict(d)
    agentes_l = sorted(set(re.findall(r"\bX[A-Z0-9]+\b", d["data"] + " " + d["question"])))
    mapeo_v2 = {ag: dicc_glob[ag] for ag in agentes_l if ag in dicc_glob}
    d_v2["data"] = pipeline.reemplazar_con_numero(d_v2["data"], mapeo_v2)
    d_v2["question"] = pipeline.reemplazar_con_numero(d_v2["question"], mapeo_v2)
    d_v2["node_mapping"] = mapeo_v2
    return d_v2


def build_v3(d):
    d_v3 = dict(d)
    agentes_l = sorted(set(re.findall(r"\bX[A-Z0-9]+\b", d["data"] + " " + d["question"])))
    mapeo_v3 = {}
    ag_preg = re.findall(r"\bX[A-Z0-9]+\b", d["question"])

    nodos_visuales = set()
    for n, c in d.get("original", {}).items():
        if isinstance(c, list) and len(c) == 2:
            nodos_visuales.add(n)

    if not d.get("clean", True):
        for n, c in d.get("supporting_noise", {}).items():
            if isinstance(c, list) and len(c) == 2:
                nodos_visuales.add(n)
        for d_name in ["disconnected_noise", "irrelevant_noise"]:
            for rel in d.get(d_name, {}).keys():
                p = rel.split(":")
                if len(p) == 2:
                    na, nb = p[0], p[1]
                    if nb in nodos_visuales and na not in nodos_visuales:
                        nodos_visuales.add(na)
                    elif na in nodos_visuales and nb not in nodos_visuales:
                        nodos_visuales.add(nb)

    if len(ag_preg) >= 2:
        G_t = nx.Graph()
        for frase in d["data"].strip().split("\n"):
            ents = re.findall(r"\bX[A-Z0-9]+\b", frase)
            if len(ents) >= 2:
                G_t.add_edge(ents[0], ents[1])
        try:
            camino = nx.shortest_path(G_t, ag_preg[0], ag_preg[1])
            for idx, n in enumerate(camino):
                mapeo_v3[n] = str(idx + 1)
        except Exception:
            pass

    c_v3 = len(mapeo_v3) + 1
    for ag in sorted(nodos_visuales):
        if ag not in mapeo_v3 and ag in agentes_l:
            mapeo_v3[ag] = str(c_v3)
            c_v3 += 1
    for ag in agentes_l:
        if ag not in mapeo_v3:
            mapeo_v3[ag] = str(c_v3)
            c_v3 += 1

    d_v3["data"] = pipeline.reemplazar_con_numero(d_v3["data"], mapeo_v3)
    d_v3["question"] = pipeline.reemplazar_con_numero(d_v3["question"], mapeo_v3)
    d_v3["node_mapping"] = mapeo_v3
    return d_v3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=143)
    ap.add_argument("--n", type=int, default=10, help="number of 64-hop instances to generate")
    ap.add_argument("--nhop", type=int, default=64)
    ap.add_argument("--out", type=str, default=os.path.join(BASE_DIR, "HOP64-SAMPLES"))
    ap.add_argument("--text-only", action="store_true",
                    help="write only the raw and solo-texto files, without drawing the photos")
    args = ap.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)

    out = args.out
    if os.path.exists(out):
        shutil.rmtree(out)

    raw_clean = os.path.join(out, "raw", "clean")
    raw_noise = os.path.join(out, "raw", "noise")
    os.makedirs(raw_clean, exist_ok=True)
    os.makedirs(raw_noise, exist_ok=True)
    for v in VERSIONES:
        os.makedirs(os.path.join(out, v), exist_ok=True)
        if args.text_only:
            continue
        for variante in VARIANTES:
            os.makedirs(os.path.join(out, v, f"FOTOS-{variante}"), exist_ok=True)

    print(f"🎲 Generando {args.n} instancias de {args.nhop} hops (seed={args.seed})...")

    clean_no_l, clean_sh_l, noise_no_l, noise_sh_l = [], [], [], []
    for i in range(args.n):
        clean_no, clean_sh, noise_no, noise_sh = generate_instance(args.nhop)
        id_foto_clean = clean_no["ID"]
        id_foto_noise = noise_no["ID"]
        for d in (clean_no, clean_sh):
            d["foto_id"], d["split"] = id_foto_clean, "test"
        for d in (noise_no, noise_sh):
            d["foto_id"], d["split"] = id_foto_noise, "test"
        clean_no_l.append(clean_no)
        clean_sh_l.append(clean_sh)
        noise_no_l.append(noise_no)
        noise_sh_l.append(noise_sh)
        print(f"  ✅ instancia {i + 1}/{args.n} generada (ID clean={id_foto_clean}, ID noise={id_foto_noise})")

    # --- write raw files (mirrors the original generator's file layout) ---
    def dump(records, path):
        with open(path, "w", encoding="utf-8") as f:
            for d in records:
                f.write(json.dumps(d) + "\n")

    dump(clean_no_l, os.path.join(raw_clean, f"qa{args.nhop}_test_no_shuffle.jsonl"))
    dump(clean_sh_l, os.path.join(raw_clean, f"qa{args.nhop}_test_shuffle.jsonl"))
    dump(noise_no_l, os.path.join(raw_noise, f"qa{args.nhop}_test_no_shuffle.jsonl"))
    dump(noise_sh_l, os.path.join(raw_noise, f"qa{args.nhop}_test_shuffle.jsonl"))
    print(f"  ✅ Raw guardado en {os.path.relpath(os.path.join(out, 'raw'), BASE_DIR)}/")

    # --- V1: order clean(no,sh) then noise(no,sh), matching step2_generar_v1 ---
    v1_records = clean_no_l + clean_sh_l + noise_no_l + noise_sh_l
    with open(os.path.join(out, "V1", "dataset-v1-solo-texto.jsonl"), "w", encoding="utf-8") as f:
        for d in v1_records:
            f.write(json.dumps(d) + "\n")
    print(f"  ✅ V1 solo-texto: {len(v1_records)} líneas")

    # --- V2 global dictionary + V2/V3 per record, same order as V1 ---
    print("\n🧠 Generando V2 y V3 solo-texto...")
    dicc_glob, c_glob = {}, 1
    for d in v1_records:
        for ag in sorted(set(re.findall(r"\bX[A-Z0-9]+\b", d["data"] + " " + d["question"]))):
            if ag not in dicc_glob:
                dicc_glob[ag] = str(c_glob)
                c_glob += 1

    v2_records = [build_v2(d, dicc_glob) for d in v1_records]
    v3_records = [build_v3(d) for d in v1_records]

    with open(os.path.join(out, "V2", "dataset-v2-solo-texto.jsonl"), "w", encoding="utf-8") as f:
        for d in v2_records:
            f.write(json.dumps(d) + "\n")
    with open(os.path.join(out, "V3", "dataset-v3-solo-texto.jsonl"), "w", encoding="utf-8") as f:
        for d in v3_records:
            f.write(json.dumps(d) + "\n")
    print(f"  ✅ V2 solo-texto: {len(v2_records)} líneas")
    print(f"  ✅ V3 solo-texto: {len(v3_records)} líneas")

    if args.text_only:
        print(f"\n✅ Listo. Salida completa en: {out}")
        return

    # --- draw photos: one per non-shuffled record (clean + noise), per version x variant ---
    print(f"\n🎨 Dibujando fotos ({args.n} clean + {args.n} noise) x 3 variantes x 3 versiones...")
    por_version = {"V1": v1_records, "V2": v2_records, "V3": v3_records}
    for v_name, records in por_version.items():
        for variante in VARIANTES:
            carpeta = os.path.join(out, v_name, f"FOTOS-{variante}")
            n_fotos = 0
            for d in records:
                if d.get("shuffled", False):
                    continue
                k = d.get("nhop", 1)
                cond = "clean" if d.get("clean", True) else "noise"
                nombre = f"k{k}_{cond}_{d['foto_id']}.png"
                ruta = os.path.join(carpeta, nombre)
                pipeline._dibujar(d, v_name, variante, ruta)
                n_fotos += 1
            print(f"  ✅ {v_name}/{variante}: {n_fotos} fotos")

    # --- consolidate text + photo, same record order as the solo-texto files ---
    print("\n🔗 Consolidando texto+foto...")
    for v_name, records in por_version.items():
        for variante in VARIANTES:
            carpeta_fotos = os.path.join(out, v_name, f"FOTOS-{variante}")
            variante_slug = variante.lower().replace("_", "-")
            ruta_out = os.path.join(out, v_name, f"dataset-{v_name.lower()}-texto-y-foto-{variante_slug}.jsonl")
            with open(ruta_out, "w", encoding="utf-8") as f:
                for d in records:
                    k = d.get("nhop", 1)
                    cond = "clean" if d.get("clean", True) else "noise"
                    nombre_foto = f"k{k}_{cond}_{d.get('foto_id')}.png"
                    ruta_absoluta = os.path.join(carpeta_fotos, nombre_foto)
                    d_out = dict(d)
                    d_out["diagram_path"] = ruta_absoluta if os.path.exists(ruta_absoluta) else "FOTO_NO_ENCONTRADA"
                    f.write(json.dumps(d_out) + "\n")
            print(f"  ✅ {v_name}/{variante}: {os.path.relpath(ruta_out, BASE_DIR)}")

    print(f"\n✅ Listo. Salida completa en: {out}")


if __name__ == "__main__":
    main()
