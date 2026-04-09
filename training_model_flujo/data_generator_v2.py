"""
Su Agua — Generador de Dataset para Edge Impulse
=================================================
Genera un dataset CSV con 5 clases de comportamiento del sistema
cisterna + tinaco para entrenamiento en Edge Impulse.

Clases:
  0 - normal
  1 - fuga_interna
  2 - nivel_bajo_cisterna
  3 - bomba_activa
  4 - llenado_tinaco

Uso:
  python generate_dataset_su_agua.py

Salida:
  su_agua_dataset.csv          — dataset completo (train + test)
  su_agua_train.csv            — 80% para entrenamiento
  su_agua_test.csv             — 20% para prueba
  su_agua_edge_impulse/        — carpeta con un CSV por muestra (formato Edge Impulse)
"""

import os
import csv
import random
import math

# ── Reproducibilidad ──────────────────────────────────────────────────────────
SEED = 42
random.seed(SEED)

# ── Parámetros globales ───────────────────────────────────────────────────────
FREQ_HZ        = 1          # 1 muestra por segundo
WINDOW_SEC     = 10         # ventana de 10 segundos
WINDOW_SAMPLES = WINDOW_SEC * FREQ_HZ   # 10 pasos por ventana
OVERLAP        = 0.5        # 50% de solapamiento entre ventanas

# Cantidad de ventanas por clase
WINDOWS_PER_CLASS = {
    "normal":              800,
    "fuga_interna":        600,
    "nivel_bajo_cisterna": 400,
    "bomba_activa":        500,
    "llenado_tinaco":      400,
}

TRAIN_RATIO = 0.80

# ── Helpers de ruido ─────────────────────────────────────────────────────────

def gauss(mu, sigma):
    """Valor gaussiano con límite mínimo en 0."""
    return max(0.0, random.gauss(mu, sigma))

def clip(val, lo, hi):
    return max(lo, min(hi, val))

def noise(val, pct=0.02):
    """Ruido relativo: ±pct × valor."""
    return val * (1.0 + random.uniform(-pct, pct))

# ── Generadores de ventanas por clase ────────────────────────────────────────

def gen_normal():
    """
    Consumo doméstico típico.
    Flujos similares en cisterna y tinaco.
    Niveles estables, caída lenta y pareja.
    """
    lv_cis = random.uniform(30.0, 85.0)
    lv_tin = random.uniform(30.0, 85.0)

    # tasa de consumo: –0.03 a –0.08 %/s
    drain_cis = random.uniform(0.03, 0.08)
    drain_tin = random.uniform(0.03, 0.08)

    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        flow_cis = gauss(8.0, 0.6)
        flow_tin = gauss(7.5, 0.5)
        dlv_cis  = round(-drain_cis + random.gauss(0, 0.01), 4)
        dlv_tin  = round(-drain_tin + random.gauss(0, 0.01), 4)
        lv_cis   = clip(lv_cis + dlv_cis, 1.0, 100.0)
        lv_tin   = clip(lv_tin + dlv_tin, 1.0, 100.0)
        rows.append([ts,
                     round(flow_cis, 2), round(lv_cis, 2),
                     round(flow_tin, 2), round(lv_tin, 2),
                     round(dlv_cis * 60, 4), round(dlv_tin * 60, 4),
                     "normal"])
    return rows


def gen_fuga_interna():
    """
    Fuga interna: flujo de cisterna elevado, flujo de tinaco bajo.
    Nivel de cisterna cae rápido. Tinaco casi estable (fuga antes del tinaco).
    """
    lv_cis = random.uniform(40.0, 80.0)
    lv_tin = random.uniform(40.0, 80.0)

    # La fuga puede ser pequeña (~25%) o grande (~60% del flujo total)
    fuga_factor = random.uniform(0.25, 0.65)
    drain_cis   = random.uniform(0.35, 0.55)   # caída acelerada

    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        flow_total = gauss(12.0, 1.2)
        flow_tin   = flow_total * (1 - fuga_factor) + random.gauss(0, 0.3)
        flow_cis   = flow_total + gauss(0, 0.5)

        dlv_cis = round(-drain_cis + random.gauss(0, 0.02), 4)
        dlv_tin = round(-0.02 + random.gauss(0, 0.01), 4)

        lv_cis = clip(lv_cis + dlv_cis, 1.0, 100.0)
        lv_tin = clip(lv_tin + dlv_tin, 1.0, 100.0)

        rows.append([ts,
                     round(max(0, flow_cis), 2), round(lv_cis, 2),
                     round(max(0, flow_tin), 2), round(lv_tin, 2),
                     round(dlv_cis * 60, 4), round(dlv_tin * 60, 4),
                     "fuga_interna"])
    return rows


def gen_nivel_bajo_cisterna():
    """
    Cisterna casi vacía (< 20%).
    Flujo reducido por baja presión. Tinaco puede estar en cualquier nivel.
    """
    lv_cis = random.uniform(5.0, 20.0)
    lv_tin = random.uniform(20.0, 85.0)
    drain  = random.uniform(0.08, 0.18)

    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        # Flujo reducido a medida que baja la presión
        pressure_factor = clip(lv_cis / 20.0, 0.1, 1.0)
        flow_cis = gauss(3.0 * pressure_factor, 0.4)
        flow_tin = gauss(2.8 * pressure_factor, 0.3)

        dlv_cis = round(-drain * pressure_factor + random.gauss(0, 0.01), 4)
        dlv_tin = round(-0.10 * pressure_factor + random.gauss(0, 0.01), 4)

        lv_cis = clip(lv_cis + dlv_cis, 0.5, 25.0)
        lv_tin = clip(lv_tin + dlv_tin, 1.0, 100.0)

        rows.append([ts,
                     round(max(0, flow_cis), 2), round(lv_cis, 2),
                     round(max(0, flow_tin), 2), round(lv_tin, 2),
                     round(dlv_cis * 60, 4), round(dlv_tin * 60, 4),
                     "nivel_bajo_cisterna"])
    return rows


def gen_bomba_activa():
    """
    Bomba encendida: cisterna aumenta (recibe agua de la red).
    Tinaco en espera. Flujo externo de llenado.
    """
    lv_cis = random.uniform(25.0, 60.0)
    lv_tin = random.uniform(20.0, 65.0)
    fill_rate = random.uniform(0.35, 0.55)   # llenado de cisterna

    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        # Casi sin consumo, bomba transfiere agua a cisterna
        flow_cis = gauss(0.3, 0.2)
        flow_tin = gauss(0.1, 0.1)

        dlv_cis = round(fill_rate + random.gauss(0, 0.02), 4)
        dlv_tin = round(0.0 + random.gauss(0, 0.01), 4)

        lv_cis = clip(lv_cis + dlv_cis, 1.0, 100.0)
        lv_tin = clip(lv_tin + dlv_tin, 1.0, 100.0)

        rows.append([ts,
                     round(max(0, flow_cis), 2), round(lv_cis, 2),
                     round(max(0, flow_tin), 2), round(lv_tin, 2),
                     round(dlv_cis * 60, 4), round(dlv_tin * 60, 4),
                     "bomba_activa"])
    return rows


def gen_llenado_tinaco():
    """
    Bomba llenando el tinaco desde la cisterna.
    Cisterna baja moderado, tinaco sube. Sin consumo doméstico activo.
    """
    lv_cis = random.uniform(35.0, 85.0)
    lv_tin = random.uniform(10.0, 55.0)
    fill_rate_tin = random.uniform(0.55, 0.75)
    drain_cis     = random.uniform(0.20, 0.35)

    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        # Flujo hacia tinaco activo, sin salida de tinaco
        flow_cis = gauss(9.5, 0.8)
        flow_tin = gauss(0.1, 0.1)

        dlv_tin = round(fill_rate_tin + random.gauss(0, 0.03), 4)
        dlv_cis = round(-drain_cis + random.gauss(0, 0.02), 4)

        lv_cis = clip(lv_cis + dlv_cis, 1.0, 100.0)
        lv_tin = clip(lv_tin + dlv_tin, 1.0, 100.0)

        rows.append([ts,
                     round(max(0, flow_cis), 2), round(lv_cis, 2),
                     round(max(0, flow_tin), 2), round(lv_tin, 2),
                     round(dlv_cis * 60, 4), round(dlv_tin * 60, 4),
                     "llenado_tinaco"])
    return rows


# ── Mapa clase → generador ────────────────────────────────────────────────────
GENERATORS = {
    "normal":              gen_normal,
    "fuga_interna":        gen_fuga_interna,
    "nivel_bajo_cisterna": gen_nivel_bajo_cisterna,
    "bomba_activa":        gen_bomba_activa,
    "llenado_tinaco":      gen_llenado_tinaco,
}

HEADER = [
    "timestamp",
    "flow_cisterna",
    "level_cisterna",
    "flow_tinaco",
    "level_tinaco",
    "dlevel_cisterna_per_min",
    "dlevel_tinaco_per_min",
    "label",
]

# ── Generación del dataset ────────────────────────────────────────────────────

def build_dataset():
    """Genera todas las ventanas y devuelve lista de listas."""
    all_windows = []
    for cls, n_windows in WINDOWS_PER_CLASS.items():
        gen = GENERATORS[cls]
        for _ in range(n_windows):
            window = gen()
            all_windows.append(window)
        print(f"  ✓ {cls:<25} {n_windows:>4} ventanas  ({n_windows * WINDOW_SAMPLES:>6} filas)")
    return all_windows


def flatten_windows(windows):
    """Aplana todas las ventanas en una lista de filas."""
    rows = []
    for w in windows:
        rows.extend(w)
    return rows


def split_windows(windows, ratio):
    """Divide lista de ventanas en train/test manteniendo distribución por clase."""
    by_class = {}
    for w in windows:
        label = w[0][-1]           # última columna de la primera fila
        by_class.setdefault(label, []).append(w)

    train, test = [], []
    for cls, cls_windows in by_class.items():
        random.shuffle(cls_windows)
        n_train = int(len(cls_windows) * ratio)
        train.extend(cls_windows[:n_train])
        test.extend(cls_windows[n_train:])

    random.shuffle(train)
    random.shuffle(test)
    return train, test


def write_csv(path, rows, header=HEADER):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"  → guardado: {path}  ({len(rows):,} filas)")


def write_edge_impulse_samples(windows, out_dir):
    """
    Genera un CSV por ventana en el formato de Edge Impulse:
    - Sin columna label en el CSV (va en el nombre del archivo)
    - Nombre de archivo: <label>.<n>.csv
    """
    os.makedirs(out_dir, exist_ok=True)
    counters = {}
    ei_header = HEADER[:-1]   # sin la columna label

    for window in windows:
        label = window[0][-1]
        counters[label] = counters.get(label, 0) + 1
        fname = f"{label}.{counters[label]:04d}.csv"
        fpath = os.path.join(out_dir, fname)
        rows_no_label = [row[:-1] for row in window]
        with open(fpath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(ei_header)
            writer.writerows(rows_no_label)

    total = sum(counters.values())
    print(f"  → {total} archivos en {out_dir}/")
    for cls, cnt in sorted(counters.items()):
        print(f"       {cls:<25} {cnt} archivos")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("\n═══════════════════════════════════════════")
    print("  Su Agua — Generador de Dataset")
    print("  Edge Impulse · Clasificación multiclase")
    print("═══════════════════════════════════════════\n")

    print("Generando ventanas por clase...")
    all_windows = build_dataset()

    total_windows = sum(WINDOWS_PER_CLASS.values())
    total_rows    = total_windows * WINDOW_SAMPLES
    print(f"\n  Total: {total_windows} ventanas · {total_rows:,} filas\n")

    # Dataset completo
    print("Escribiendo archivos CSV...")
    all_rows = flatten_windows(all_windows)
    write_csv("su_agua_dataset.csv", all_rows)

    # Split train / test
    train_windows, test_windows = split_windows(all_windows, TRAIN_RATIO)
    write_csv("su_agua_train.csv", flatten_windows(train_windows))
    write_csv("su_agua_test.csv",  flatten_windows(test_windows))

    # Formato Edge Impulse (un CSV por muestra)
    print("\nGenerando carpeta Edge Impulse (un CSV por ventana)...")
    write_edge_impulse_samples(train_windows, "su_agua_edge_impulse/train")
    write_edge_impulse_samples(test_windows,  "su_agua_edge_impulse/test")

    # Resumen estadístico
    print("\n──────────────────────────────────────────")
    print("  Resumen")
    print("──────────────────────────────────────────")
    n_train = len(train_windows) * WINDOW_SAMPLES
    n_test  = len(test_windows)  * WINDOW_SAMPLES
    print(f"  Train: {n_train:>7,} filas  ({len(train_windows)} ventanas)")
    print(f"  Test:  {n_test:>7,} filas  ({len(test_windows)} ventanas)")
    print(f"  Frecuencia: {FREQ_HZ} Hz · Ventana: {WINDOW_SEC}s · Overlap: {int(OVERLAP*100)}%")
    print(f"  Features: 6 (flow×2, level×2, Δlevel×2)")
    print(f"  Clases:   {len(WINDOWS_PER_CLASS)}")
    print("\n  Listo. Sube su_agua_train.csv y su_agua_test.csv a Edge Impulse")
    print("  o usa la carpeta su_agua_edge_impulse/ con el CLI:\n")
    print("    edge-impulse-uploader --category training su_agua_edge_impulse/train/*.csv")
    print("    edge-impulse-uploader --category testing  su_agua_edge_impulse/test/*.csv\n")


if __name__ == "__main__":
    main()



