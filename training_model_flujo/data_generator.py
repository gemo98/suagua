import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# =========================
# CONFIGURACIÓN
# =========================
NUM_SAMPLES = 4200
START_DATE = datetime(2024, 3, 1)

data = []

# =========================
# LÓGICA DE BOMBA
# =========================
def decidir_bomba(tinaco, cisterna):
    if tinaco < 30 and cisterna > 25:
        return 1
    elif tinaco > 80 or cisterna < 15:
        return 0
    else:
        return 0

# =========================
# LÓGICA DE CLASIFICACIÓN (ML)
# =========================
def generar_label(flujo, hora, tinaco):
    if 0 <= hora <= 5:
        if flujo < 0.1:
            return "nocturno_ok"
        elif 0.3 <= flujo <= 1.5:
            return "fuga_probable"
    if flujo < 0.05 and tinaco < 20:
        return "desabasto_riesgo"
    return "normal"

# =========================
# GENERACIÓN DEL DATASET
# =========================
for i in range(NUM_SAMPLES):
    timestamp = START_DATE + timedelta(seconds=i * 30)
    hora = timestamp.hour + timestamp.minute / 60.0

    # Simulación de flujo
    if 0 <= hora <= 5:
        flujo = np.random.uniform(0.0, 1.5)
    else:
        flujo = np.random.uniform(0.3, 5.0)

    # Simulación de niveles
    tinaco = np.random.randint(10, 100)
    cisterna = np.random.randint(20, 100)

    # Etiquetas
    label = generar_label(flujo, hora, tinaco)
    bomba = decidir_bomba(tinaco, cisterna)

    data.append([
        int(timestamp.timestamp()),  # timestamp numérico (Edge Impulse)
        round(flujo, 2),
        round(hora, 2),
        tinaco,
        cisterna,
        label,
        bomba
    ])

# =========================
# CREAR DATAFRAME
# =========================
df = pd.DataFrame(data, columns=[
    "timestamp",
    "flujo_lpm",
    "hora_del_dia",
    "nivel_tinaco_pct",
    "nivel_cisterna_pct",
    "label",
    "bomba_encendida"
])

# # =========================
# # GUARDAR DATASET GENERAL
# # =========================
# df.to_csv("datos_suagua_train.csv", index=False)
# print("Dataset general generado ✅")

# =========================
# SEPARAR POR CLASE (Edge Impulse)
# =========================
for label in df["label"].unique():
    df_label = df[df["label"] == label].copy()

    # Quitar columna label (Edge Impulse no la usa en CSV)
    df_label = df_label.drop(columns=["label"])

    # Guardar archivo por clase
    filename = f"{label}.csv"
    df_label.to_csv(filename, index=False)


CHUNK_SIZE = 100 # Cada archivo tendrá 100 filas (aprox. 50 mins de datos)

for label_name in df["label"].unique():
    df_label = df[df["label"] == label_name].copy()
    df_label = df_label.drop(columns=["label"])
    
    # Dividir en fragmentos
    for i in range(0, len(df_label), CHUNK_SIZE):
        chunk = df_label.iloc[i : i + CHUNK_SIZE]
        # Nombre del archivo: etiqueta + número de fragmento
        filename = f"{label_name}.{i//CHUNK_SIZE}.csv"
        chunk.to_csv(filename, index=False)
        print(f"Generado: {filename}")