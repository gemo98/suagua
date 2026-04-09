"""
SuAgua — Dataset optimizado (versión ligera)
"""

import os
import csv
import random

SEED = 42
random.seed(SEED)

FREQ_HZ = 1
WINDOW_SEC = 120   # 🔥 reducido
WINDOW_SAMPLES = FREQ_HZ * WINDOW_SEC

TRAIN_RATIO = 0.8

# 🔥 DATASET REDUCIDO
WINDOWS_PER_CLASS = {
    "normal": 120,
    "incrustacion": 100,
    "desgaste": 100,
    "critico": 80,
}

def gen_normal():
    ph = random.uniform(6.8, 7.4)
    tds = random.uniform(100, 300)
    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        dph = random.gauss(0, 0.002)
        dtds = random.gauss(0, 1)
        ph += dph + random.gauss(0, 0.01)
        tds += dtds + random.gauss(0, 2)
        rows.append([ts, ph, tds, dph, dtds, "normal"])
    return rows

def gen_incrustacion():
    ph = random.uniform(7.5, 8.2)
    tds = random.uniform(300, 600)
    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        dph = random.uniform(0.002, 0.01)
        dtds = random.gauss(0, 2)
        ph += dph + random.gauss(0, 0.01)
        tds += dtds + random.gauss(0, 3)
        rows.append([ts, ph, tds, dph, dtds, "incrustacion"])
    return rows

def gen_desgaste():
    ph = random.uniform(6.5, 7.2)
    tds = random.uniform(500, 900)
    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        dph = random.gauss(0, 0.003)
        dtds = random.uniform(2, 6)
        ph += dph + random.gauss(0, 0.02)
        tds += dtds + random.gauss(0, 5)
        rows.append([ts, ph, tds, dph, dtds, "desgaste"])
    return rows

def gen_critico():
    ph = random.uniform(8.5, 9.5)
    tds = random.uniform(800, 1500)
    rows = []
    for i in range(WINDOW_SAMPLES):
        ts = i * 1000
        dph = random.uniform(0.01, 0.03)
        dtds = random.uniform(5, 15)
        ph += dph + random.gauss(0, 0.03)
        tds += dtds + random.gauss(0, 10)
        rows.append([ts, ph, tds, dph, dtds, "critico"])
    return rows

GENERATORS = {
    "normal": gen_normal,
    "incrustacion": gen_incrustacion,
    "desgaste": gen_desgaste,
    "critico": gen_critico,
}

def build_dataset():
    windows = []
    for cls, n in WINDOWS_PER_CLASS.items():
        for _ in range(n):
            windows.append(GENERATORS[cls]())
    return windows

def split_windows(windows, ratio):
    by_class = {}
    for w in windows:
        label = w[0][-1]
        by_class.setdefault(label, []).append(w)

    train, test = [], []
    for cls, ws in by_class.items():
        random.shuffle(ws)
        n_train = int(len(ws) * ratio)
        train += ws[:n_train]
        test += ws[n_train:]

    return train, test

def write_ei_format(windows, path):
    os.makedirs(path, exist_ok=True)
    counters = {}
    for w in windows:
        label = w[0][-1]
        counters[label] = counters.get(label, 0) + 1
        fname = f"{label}.{counters[label]:04d}.csv"
        with open(os.path.join(path, fname), "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "ph", "tds", "dph", "dtds"])
            writer.writerows([r[:-1] for r in w])

def main():
    windows = build_dataset()
    train, test = split_windows(windows, TRAIN_RATIO)

    write_ei_format(train, "suagua_calidad/train")
    write_ei_format(test, "suagua_calidad/test")

    print("Dataset ligero listo")

if __name__ == "__main__":
    main()