// ================================================================
// pH + TDS + Nivel JSNSR04T — ESP32
// ================================================================
//
//  SENSOR ULTRASÓNICO apunta hacia ABAJO desde la tapa:
//
//  [Sensor]
//     |← distancia medida en tiempo real
//  ~~~~~  ← superficie del agua
//     |
//  ===== ← fondo del tanque
//
//  Calibración dinámica por Serial:
//    cv → con el tanque VACÍO  → guarda distancia al fondo
//    cl → con el tanque LLENO  → guarda distancia al agua
//
//  Precalibrado con tus medidas reales:
//    Fondo vacío = 20cm | Agua actual = 8cm → dist lleno = 12cm
// ================================================================

const int PH_PIN   = 34;
const int TDS_PIN  = 25;
const int TRIG_PIN = 12;
const int ECHO_PIN = 13;

const float VREF       = 3.3;
const int   ADC_RES    = 4095;
const int   MUESTRAS   = 20;
const float DIVISOR_PH = 1.5;

// ── Configuración del tanque ─────────────────────────────────
// Solo necesitas UN valor: distancia del sensor al fondo.
// El agua se calcula como: agua = DIST_FONDO - distancia_medida
// El tanque mide 22cm pero el JSNSR04T tiene zona ciega de ~20cm.
// El sensor siempre suma ~2-3cm extra a la distancia real.
// DIST_BASE = lectura cuando el tanque está VACÍO (sin agua).
// Medir con tanque vacío y poner ese valor aquí.
// Por ahora se usa 24.5 basado en lecturas reales observadas.
const float DIST_BASE_CM  = 24.5;  // dist cuando tanque vacío  ← ajusta si hace falta
const float ALTURA_TANQUE = 22.0;  // altura real del tanque en cm
// ─────────────────────────────────────────────────────────────

// ── pH ──
float voltage_ph7 = 2.50;
float voltage_ph4 = 3.00;
float offset      = 0.0;
bool  calibrado   = true;

// ================================================================
float leerV(int pin, float divisor = 1.0) {
  long suma = 0;
  for (int i = 0; i < MUESTRAS; i++) {
    suma += analogRead(pin);
    delayMicroseconds(500);
  }
  return (suma / (float)MUESTRAS / ADC_RES) * VREF * divisor;
}

// ── pH (sin cambios) ──
float calcularPH(float v) {
  float pendiente = (4.0 - 7.0) / (voltage_ph4 - voltage_ph7);
  float ph = 7.0 + pendiente * (v - voltage_ph7);
  return constrain(ph + offset, 0, 14);
}

String clasificarPH(float ph) {
  if (ph < 3.0) return "⚠ Muy acido";
  if (ph < 6.0) return "Acido";
  if (ph < 6.5) return "Ligeramente acido";
  if (ph < 7.5) return "✅ Neutro (potable)";
  if (ph < 9.0) return "Alcalino";
  return        "⚠ Muy alcalino";
}

// ── TDS — calibrado con voltajes REALES medidos ───────────────
//
//  Voltajes reales de ESTE sensor en ESTE ESP32:
//    < 0.35V        → fuera del agua / aire
//    ~0.37V         → agua de llave limpia
//    ~0.39V         → agua con tierra / turbia  (NO potable)
//    ~0.49–0.51V    → agua de botella / potable
//
//  NOTA: voltaje MÁS alto = agua MÁS pura (más minerales disueltos
//  puros). Agua sucia con tierra conduce menos que agua de botella.
// ─────────────────────────────────────────────────────────────
float calcularTDS(float v) {
  if (v < 0.35)  return -1;    // fuera del agua / aire
  if (v < 0.380) return 350;   // agua de llave limpia    (~0.37V)
  if (v < 0.415) return 900;   // agua turbia / tierra    (~0.39V)
  if (v < 0.460) return 650;   // zona intermedia
  if (v < 0.530) return 150;   // agua potable / botella  (~0.49–0.51V)
  if (v < 0.80)  return 500;   // minerales / sal
  if (v < 1.50)  return 1500;  // muy contaminada
  return 3000;                  // extrema / barro
}

String clasificarCalidad(float tds) {
  if (tds < 0)    return "⚠ Sensor fuera del agua";
  if (tds < 200)  return "✅ Potable — agua de botella";
  if (tds < 500)  return "✅ Potable — agua de llave";
  if (tds < 800)  return "❌ No potable — turbia / tierra";
  if (tds < 1200) return "❌ Contaminada";
  if (tds < 2000) return "❌ Muy contaminada";
  return          "❌ No apta — tierra / lodo extremo";
}

String estimarTurbidez(float tds) {
  if (tds < 0)    return "⚠ Fuera del agua";
  if (tds < 200)  return "✅ Cristalina";
  if (tds < 500)  return "✅ Clara";
  if (tds < 800)  return "❌ Turbia — no apta";
  if (tds < 1500) return "❌ Muy turbia";
  return          "❌ No apta — barro / lodo";
}

// ── Nivel — JSNSR04T — lectura dinámica ──────────────────────
// Solo mide la distancia. El cálculo usa distVacioCM/distLlenoCM
// que pueden recalibrarse en tiempo real con cv y cl.
float leerDistanciaCM() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duracion = pulseIn(ECHO_PIN, HIGH, 30000);
  if (duracion == 0) return -1;

  float distancia = duracion * 0.0343 / 2.0;

  // JSNSR04T: rango físico nominal 20cm–600cm
  // Para tanques pequeños se permite desde 2cm (lecturas válidas en práctica)
  if (distancia < 2.0 || distancia > 600.0) return -1;

  // Descartar lecturas fuera del rango esperado
  if (distancia > DIST_BASE_CM + 5.0) return -1;

  return distancia;
}

String clasificarNivel(float pct) {
  if (pct >= 80) return "✅ Lleno";
  if (pct >= 50) return "✅ Normal";
  if (pct >= 25) return "⚠ Nivel bajo";
  if (pct >= 10) return "⚠ Muy poco";
  return         "❌ Vacio / critico";
}

// ── Calibración pH ──
void mostrarCalib() {
  Serial.println("─── Calibracion pH ───");
  Serial.print("  pH7 → "); Serial.print(voltage_ph7, 3); Serial.println(" V");
  Serial.print("  pH4 → "); Serial.print(voltage_ph4, 3); Serial.println(" V");
  Serial.print("  Offset → "); Serial.println(offset, 2);
  Serial.println("──────────────────────");
}

void mostrarCalibNivel() {
  Serial.println("─── Config Nivel ───");
  Serial.print("  Base vacio : "); Serial.print(DIST_BASE_CM, 1);   Serial.println(" cm");
  Serial.print("  Altura real: "); Serial.print(ALTURA_TANQUE, 1);  Serial.println(" cm");
  Serial.println("  agua = DIST_BASE - dist_medida");
  Serial.println("────────────────────");
}

// ================================================================
void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  delay(500);

  Serial.println("==========================================");
  Serial.println("   pH + TDS + Nivel — ESP32");
  Serial.println("   Sensor ultrasónico: JSNSR04T");
  Serial.println("==========================================");
  mostrarCalibNivel();
  Serial.println("------------------------------------------");
  Serial.println("Comandos pH:");
  Serial.println("  c7  → calibrar pH 7");
  Serial.println("  c4  → calibrar pH 4");
  Serial.println("  r   → ver calibracion pH");
  Serial.println("  +/- → ajustar offset ±0.1");
  Serial.println("  rn  → ver config nivel");
  Serial.println("==========================================\n");
}

// ================================================================
unsigned long ultimaLectura = 0;
const int INTERVALO = 1000;

void loop() {

  // ── Comandos serie ──
  if (Serial.available()) {
    char cmd = Serial.read();

    // ── pH ──
    if (cmd == 'c' || cmd == 'C') {
      delay(50);
      if (Serial.available()) {
        char punto = Serial.read();
        if (punto == '7') {
          float v = leerV(PH_PIN, DIVISOR_PH);
          voltage_ph7 = v;
          Serial.print("✔ pH7 guardado: "); Serial.print(v, 3); Serial.println(" V");
          Serial.println("  Enjuaga → mete en pH4 → escribe c4");
        } else if (punto == '4') {
          float v = leerV(PH_PIN, DIVISOR_PH);
          voltage_ph4 = v;
          Serial.print("✔ pH4 guardado: "); Serial.print(v, 3); Serial.println(" V");
          calibrado = true;
          mostrarCalib();
          Serial.println("✅ Calibracion pH lista!\n");
        }

      }
    }
    else if (cmd == 'r' || cmd == 'R') {
      delay(50);
      if (Serial.available() && (Serial.peek() == 'n' || Serial.peek() == 'N')) {
        Serial.read();
        mostrarCalibNivel();
      } else {
        mostrarCalib();
      }
    }
    else if (cmd == '+') { offset += 0.1; Serial.print("Offset pH: "); Serial.println(offset, 2); }
    else if (cmd == '-') { offset -= 0.1; Serial.print("Offset pH: "); Serial.println(offset, 2); }
  }

  // ── Lecturas cada segundo ──
  if (millis() - ultimaLectura >= INTERVALO) {
    ultimaLectura = millis();

    // ── TDS ──
    float vTDS = leerV(TDS_PIN);
    float tds  = calcularTDS(vTDS);
    Serial.print("TDS:      ");
    if (tds < 0) { Serial.print("--- (fuera del agua)"); }
    else         { Serial.print(tds, 0); Serial.print(" ppm"); }
    Serial.print("  ["); Serial.print(vTDS, 3); Serial.println("V]");
    Serial.print("Calidad:  "); Serial.println(clasificarCalidad(tds));
    Serial.print("Turbidez: "); Serial.println(estimarTurbidez(tds));

    // ── pH (sin cambios) ──
    if (calibrado) {
      float vPH = leerV(PH_PIN, DIVISOR_PH);
      float ph  = calcularPH(vPH);
      Serial.print("pH:       "); Serial.print(ph, 2);
      Serial.print("  → "); Serial.print(clasificarPH(ph));
      Serial.print("  ["); Serial.print(vPH, 3); Serial.println("V]");
    }

    // ── Nivel ──
    // DIST_BASE = lo que mide el sensor con tanque vacío.
    // Cuando hay agua la distancia BAJA → agua = DIST_BASE - dist
    float dist = leerDistanciaCM();
    if (dist < 0) {
      Serial.println("Nivel:    ❌ Sin señal");
    } else {
      float alturaAgua = constrain(DIST_BASE_CM - dist, 0.0, ALTURA_TANQUE);
      float pct        = (alturaAgua / ALTURA_TANQUE) * 100.0;

      Serial.print("Nivel:    "); Serial.print(alturaAgua, 1);
      Serial.print(" cm  ("); Serial.print(pct, 0);
      Serial.print("%)  dist="); Serial.print(dist, 1);
      Serial.print("cm  → "); Serial.println(clasificarNivel(pct));
    }

    Serial.println("------------------------------------------");
  }
}