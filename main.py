"""Caja de carga crítica: lee sensores, activa la alarma y publica eventos."""
from machine import Pin, I2C
import json
import math
import struct
import time

# ---------- CONFIGURACIÓN ----------
USAR_WIFI = False          # True cuando secretos.py esté completo
RUTA = "Ruta-A"
DEVICE_ID = "caja-01"
TOPIC = b"carga/caja-01/eventos"   # el mismo del simulador

VIB_ACTIVO = 1             # valor del pin cuando HAY vibración (ver pruebas.py)
INC_ACTIVO = 1             # valor del pin cuando HAY inclinación (ver pruebas.py)

UMBRAL_CAIDA_G = 0.4       # provisionales: ajustar con pruebas
UMBRAL_GOLPE_G = 2.5
MUESTRAS_CAIDA = 3         # lecturas seguidas para confirmar caída
ESPERA_REPETIR_MS = 2000   # evita repetir el mismo evento sin parar
ENVIO_NORMAL_MS = 10000
ALARMA_MS = 800

# ---------- PINES ----------
led = Pin(23, Pin.OUT, value=1)       # encendido = sistema funcionando
buzzer = Pin(18, Pin.OUT, value=0)
vib = Pin(27, Pin.IN)
inc = Pin(26, Pin.IN)
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
MPU = 0x68

# La vibración dura muy poco: una interrupción evita perderla
hubo_vibracion = False

def al_vibrar(pin):
    global hubo_vibracion
    hubo_vibracion = True

vib.irq(trigger=Pin.IRQ_RISING if VIB_ACTIVO else Pin.IRQ_FALLING, handler=al_vibrar)


def iniciar_mpu():
    i2c.writeto_mem(MPU, 0x6B, b"\x00")   # despertar
    i2c.writeto_mem(MPU, 0x1C, b"\x10")   # acelerómetro ±8 g
    i2c.writeto_mem(MPU, 0x1B, b"\x08")   # giroscopio ±500 °/s
    time.sleep_ms(100)


def leer_mpu():
    datos = i2c.readfrom_mem(MPU, 0x3B, 14)
    ax, ay, az, _, gx, gy, gz = struct.unpack(">7h", datos)
    accel = {"x": round(ax / 4096, 2), "y": round(ay / 4096, 2), "z": round(az / 4096, 2)}
    gyro = {"x": round(gx / 65.5, 2), "y": round(gy / 65.5, 2), "z": round(gz / 65.5, 2)}
    return accel, gyro


# ---------- RED ----------
cliente = None
ultimo_intento = None
hora_ok = False


def conectar():
    global cliente, hora_ok
    import network
    import ntptime
    import secretos as s
    from umqtt.simple import MQTTClient

    wifi = network.WLAN(network.STA_IF)
    wifi.active(True)
    if not wifi.isconnected():
        wifi.connect(s.WIFI_NOMBRE, s.WIFI_CLAVE)
        for _ in range(20):
            if wifi.isconnected():
                break
            time.sleep_ms(500)
    if not wifi.isconnected():
        raise OSError("sin Wi-Fi")
    if not hora_ok:
        ntptime.settime()
        hora_ok = True
    nuevo = MQTTClient(DEVICE_ID, s.MQTT_HOST, port=s.MQTT_PORT,
                       user=s.MQTT_USER, password=s.MQTT_PASSWORD)
    nuevo.connect()
    cliente = nuevo
    print("Conectado a Wi-Fi y MQTT")


def fecha_hora():
    if not hora_ok:
        return None
    t = time.localtime(time.time() - 6 * 3600)   # Costa Rica
    return "%04d-%02d-%02dT%02d:%02d:%02d-06:00" % t[:6]


def publicar(evento):
    global cliente, ultimo_intento
    mensaje = json.dumps(evento)
    print(mensaje)
    if not USAR_WIFI:
        return
    try:
        if cliente is None:
            ahora = time.ticks_ms()
            if ultimo_intento is not None and time.ticks_diff(ahora, ultimo_intento) < 30000:
                return
            ultimo_intento = ahora
            conectar()
            evento["timestamp"] = fecha_hora()
            mensaje = json.dumps(evento)
        cliente.publish(TOPIC, mensaje)
    except Exception as error:
        print("Error de red:", error)
        cliente = None


# ---------- PROGRAMA PRINCIPAL ----------
iniciar_mpu()
if USAR_WIFI:
    try:
        conectar()
    except Exception as error:
        print("Error de red:", error)

print("Sistema listo")
bajas = 0
ultimo = {}
ultimo_normal = time.ticks_ms()
fin_alarma = None

while True:
    try:
        accel, gyro = leer_mpu()
        total = math.sqrt(sum(v * v for v in accel.values()))
    except OSError:
        accel = gyro = total = None       # fallo de lectura del giroscopio

    vibrando = hubo_vibracion or vib.value() == VIB_ACTIVO
    hubo_vibracion = False
    inclinado = inc.value() == INC_ACTIVO
    bajas = bajas + 1 if total is not None and total < UMBRAL_CAIDA_G else 0

    if bajas >= MUESTRAS_CAIDA:
        tipo = "caida_libre"
    elif total is not None and total > UMBRAL_GOLPE_G:
        tipo = "golpe"
    elif inclinado:
        tipo = "inclinacion"
    elif vibrando:
        tipo = "vibracion"
    else:
        tipo = "normal"

    ahora = time.ticks_ms()
    if tipo == "normal":
        enviar = time.ticks_diff(ahora, ultimo_normal) >= ENVIO_NORMAL_MS
        if enviar:
            ultimo_normal = ahora
    else:
        enviar = tipo not in ultimo or time.ticks_diff(ahora, ultimo[tipo]) >= ESPERA_REPETIR_MS
        if enviar:
            ultimo[tipo] = ahora
            buzzer.on()
            fin_alarma = time.ticks_add(ahora, ALARMA_MS)

    if fin_alarma is not None and time.ticks_diff(ahora, fin_alarma) >= 0:
        buzzer.off()
        fin_alarma = None

    if enviar:
        publicar({
            "device_id": DEVICE_ID,
            "ruta": RUTA,
            "timestamp": fecha_hora(),
            "origen": "real",
            "tipo_evento": tipo,
            "accel_g": accel,
            "gyro_dps": gyro,
            "vibracion": int(vibrando),
            "inclinacion": int(inclinado),
        })

    time.sleep_ms(20)