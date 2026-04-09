from arduino.app_utils import *
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler
from edge_impulse_linux.runner import ImpulseRunner
import json, requests

logger = Logger("su-agua")

# ── Edge Impulse ──────────────────────────────────────────────────────────────
MODEL_PATH = "/app/python/su_agua_model.eim"
runner = ImpulseRunner(MODEL_PATH)
runner.init()
logger.info("Modelo Edge Impulse cargado")

# ── Estado global ─────────────────────────────────────────────────────────────
estado = {
    "clasificacion": "desconocido",
    "scores": {},
    "sensores": {},
    "bomba": False,
    "bomba_modo": "auto"   # "auto" o "manual"
}

# IP del ESP32C de la bomba (actualizar cuando esté disponible)
ESP32_BOMBA_URL = "http://0.0.0.0/bomba"

# ── Ventana deslizante ────────────────────────────────────────────────────────
ventana = []
level_cis_prev = None
level_tin_prev = None

# ── Clasificación ─────────────────────────────────────────────────────────────
def clasificar(fc, lc, ft, lt, dlc, dlt):
    global ventana

    ventana.append([fc, lc, ft, lt, dlc, dlt])
    if len(ventana) > 10:
        ventana.pop(0)

    if len(ventana) < 10:
        logger.info(f"Acumulando ventana: {len(ventana)}/10 muestras")
        return

    features = [v for muestra in ventana for v in muestra]
    result = runner.classify(features)
    scores = result['result']['classification']
    clase = max(scores, key=scores.get)

    estado["clasificacion"] = clase
    estado["scores"] = {k: round(v, 4) for k, v in scores.items()}
    logger.info(f"Clasificación: {clase} | {estado['scores']}")

    # Solo actúa en modo automático
    if estado["bomba_modo"] == "auto":
        encender = clase in ("nivel_bajo_cisterna", "bomba_activa", "llenado_tinaco")
        set_bomba(encender, origen="auto")

# ── Control de bomba ──────────────────────────────────────────────────────────
def set_bomba(encender: bool, origen: str = "manual"):
    if encender == estado["bomba"]:
        return  # sin cambio, no manda request innecesario

    estado["bomba"] = encender
    logger.info(f"Bomba -> {'ON' if encender else 'OFF'} [{origen}]")

    # Cuando el ESP32C de la bomba esté listo, descomentar:
    # try:
    #     requests.post(ESP32_BOMBA_URL,
    #                   json={"bomba": encender},
    #                   timeout=2)
    # except Exception as e:
    #     logger.warning(f"No se pudo contactar ESP32C bomba: {e}")

# ── Servidor HTTP ─────────────────────────────────────────────────────────────
class APIHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # silencia logs de cada request

    def _responder(self, codigo: int, datos: dict):
        body = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # Estado completo del sistema
        if self.path == "/estado":
            self._responder(200, estado)

        # Control manual de bomba
        elif self.path == "/bomba/on":
            estado["bomba_modo"] = "manual"
            set_bomba(True, origen="manual")
            self._responder(200, {"ok": True, "bomba": True, "modo": "manual"})

        elif self.path == "/bomba/off":
            estado["bomba_modo"] = "manual"
            set_bomba(False, origen="manual")
            self._responder(200, {"ok": True, "bomba": False, "modo": "manual"})

        # Devuelve control al modelo EI
        elif self.path == "/bomba/auto":
            estado["bomba_modo"] = "auto"
            self._responder(200, {"ok": True, "modo": "auto"})

        else:
            self._responder(404, {"error": "endpoint no encontrado"})

    def do_POST(self):
        # Recibe datos de sensores del ESP32C
        if self.path == "/datos":
            global level_cis_prev, level_tin_prev
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                datos = json.loads(body)

                fc  = float(datos["flow_cisterna"])
                lc  = float(datos["level_cisterna"])
                ft  = float(datos["flow_tinaco"])
                lt  = float(datos["level_tinaco"])
                ph  = float(datos.get("ph",  0.0))
                tds = float(datos.get("tds", 0.0))

                # Delta de nivel por minuto
                dlc = ((lc - level_cis_prev) * 60) if level_cis_prev is not None else 0.0
                dlt = ((lt - level_tin_prev) * 60) if level_tin_prev is not None else 0.0
                level_cis_prev = lc
                level_tin_prev = lt

                # Actualiza estado con todos los sensores (ph y tds solo informativos)
                estado["sensores"] = {
                    "flow_cisterna":  round(fc,  2),
                    "level_cisterna": round(lc,  2),
                    "flow_tinaco":    round(ft,  2),
                    "level_tinaco":   round(lt,  2),
                    "ph":             round(ph,  2),
                    "tds":            round(tds, 1)
                }

                clasificar(fc, lc, ft, lt, dlc, dlt)
                self._responder(200, {"ok": True})

            except KeyError as e:
                self._responder(400, {"error": f"Campo faltante: {e}"})
            except Exception as e:
                self._responder(500, {"error": str(e)})
        else:
            self._responder(404, {"error": "endpoint no encontrado"})

def iniciar_api():
    server = HTTPServer(("0.0.0.0", 8000), APIHandler)
    logger.info("API HTTP escuchando en 0.0.0.0:8000")
    server.serve_forever()

Thread(target=iniciar_api, daemon=True).start()

logger.info("Su Agua iniciado")
App.run()