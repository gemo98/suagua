  ESP32 - Electroválvula 12V (NC) + Caudalímetro YFS201
  =====================================================
  Pin 26 → Relé/MOSFET que activa la electroválvula (NC)
  Pin 34 → Señal de pulsos del YFS201

  Ciclo: Abre 5 seg → Cierra 5 seg (loop continuo)

  YFS201: F(Hz) = 7.5 × Q(L/min)
          450 pulsos = 1 litro
*/

#define VALVE_PIN  26
#define FLOW_PIN   34

volatile unsigned int pulseCount = 0;
float totalLitros = 0.0;

const float PULSOS_POR_LITRO = 450.0;
const float FACTOR_CAUDAL    = 7.5;

unsigned long tiempoAnterior = 0;
unsigned long tiempoMedicion = 0;
bool valvulaAbierta = false;
int  ciclo = 0;

void IRAM_ATTR contarPulso() {
  pulseCount++;
}

void abrirValvula() {
  digitalWrite(VALVE_PIN, HIGH);
  Serial.println("Electrovalvula ABIERTA");
}

void cerrarValvula() {
  digitalWrite(VALVE_PIN, LOW);
  Serial.println("Electrovalvula CERRADA");
}

void setup() {
  Serial.begin(115200);
  delay(500);

  pinMode(VALVE_PIN, OUTPUT);
  digitalWrite(VALVE_PIN, LOW);

  pinMode(FLOW_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FLOW_PIN), contarPulso, RISING);

  Serial.println("ESP32 - Electrovalvula + YFS201");
  Serial.println("Ciclo: 5s ABIERTA -> 5s CERRADA");

  ciclo++;
  Serial.printf("-- Ciclo #%d --\n", ciclo);
  abrirValvula();
  valvulaAbierta = true;
  tiempoAnterior = millis();
  tiempoMedicion = millis();
  pulseCount = 0;
}

void loop() {
  unsigned long ahora = millis();

  // Muestreo cada 1 segundo
  if (ahora - tiempoMedicion >= 1000) {
    tiempoMedicion = ahora;

    noInterrupts();
    unsigned int pulsos = pulseCount;
    pulseCount = 0;
    interrupts();

    float caudal_lmin = pulsos / FACTOR_CAUDAL;
    float caudal_ls   = caudal_lmin / 60.0;
    float litros      = pulsos / PULSOS_POR_LITRO;
    totalLitros      += litros;

    float area       = 3.14159 * 0.003 * 0.003;
    float caudal_m3s = caudal_ls / 1000.0;
    float velocidad  = caudal_m3s / area;

    unsigned long elapsed = (ahora - tiempoAnterior) / 1000;

    Serial.printf("[%lus] Caudal: %.2f L/min | Vel: %.3f m/s | Pulsos: %u | Acum: %.4f L\n",
                  elapsed, caudal_lmin, velocidad, pulsos, totalLitros);

    if (!valvulaAbierta && pulsos > 0) {
      Serial.printf("AVISO: %u pulsos con valvula cerrada (goteo?)\n", pulsos);
    }
  }

  // Cambio de estado cada 5 segundos
  if (ahora - tiempoAnterior >= 5000) {
    tiempoAnterior = ahora;

    if (valvulaAbierta) {
      cerrarValvula();
      valvulaAbierta = false;
    } else {
      ciclo++;
      Serial.printf("\n-- Ciclo #%d --\n", ciclo);
      abrirValvula();
      valvulaAbierta = true;
    }
  }
}