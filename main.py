"""Caja de carga crítica: lee sensores, activa la alarma y publica eventos."""
from machine import Pin, I2C, PWM
import json
import math
import struct
import time

# ---------- CONFIGURACIÓN ----------
USAR_WIFI = False          # True cuando secretos.py esté completo
RUTA = "Ruta-A"
DEVICE_ID = "caja-01"
TOPIC = b"carga/caja-01/eventos"   # el mismo del simulador

UMBRAL_CAIDA_G = 0.4       # provisionales: ajustar con pruebas
UMBRAL_GOLPE_G = 1.8       # en veces la gravedad de reposo
UMBRAL_VIBRACION_G = 0.15  # cuánto se aleja de 1 g
VENTANA = 15               # lecturas analizadas (unos 0,3 s)
MUESTRAS_VIBRACION = 4     # lecturas agitadas dentro de la ventana
UMBRAL_INCLINACION = 25    # grados (en X o en Y) respecto a la posición inicial
MOSTRAR_PANEL = True       # resumen sencillo en la consola (para calibrar)
MOSTRAR_JSON = False       # True: imprime también el mensaje completo
PANEL_MS = 500             # cada cuánto se actualiza el resumen
MUESTRAS_CAIDA = 3         # lecturas seguidas para confirmar caída
ESPERA_REPETIR_MS = 3000   # evita repetir el mismo evento sin parar
ENVIO_NORMAL_MS = 10000
ALARMA_MS = 500            # sonido A (nivel alto fijo): cualquier movimiento
ALARMA_FUERTE_MS = 2000    # sonido B (tono PWM): eventos graves
UMBRAL_FUERTE_G = 3.0      # fuerza desde la cual suena el sonido B
# El sonido B también suena, sin parar, mientras la inclinación supere UMBRAL_INCLINACION
SONIDO_FUERTE = "pwm"      # "pwm" = tono de 2 kHz | "pulsos" = pitidos rápidos
FRECUENCIA_HZ = 2000

# ---------- PINES ----------
led = Pin(23, Pin.OUT, value=0)       # enciende junto con el sonido B (alarma fuerte)
buzzer = Pin(18, Pin.OUT, value=0)
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
MPU = 0x68
pwm = None


def sonido_suave():
    """Sonido A: nivel alto fijo."""
    buzzer.on()


def sonido_fuerte():
    """Sonido B: tono PWM (o pitidos rápidos si SONIDO_FUERTE = "pwm" )."""
    global pwm
    led.on()
    if SONIDO_FUERTE == "pwm" and pwm is None:
        pwm = PWM(Pin(18), freq=FRECUENCIA_HZ, duty=512)


def silencio():
    global pwm, buzzer
    led.off()
    if pwm is not None:
        pwm.deinit()
        pwm = None
        buzzer = Pin(18, Pin.OUT, value=0)
    buzzer.off()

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


def magnitud(a):
    return math.sqrt(sum(a[e] * a[e] for e in "xyz"))


def calibrar():
    """Guarda la posición inicial: la caja debe estar quieta."""
    suma = {"x": 0, "y": 0, "z": 0}
    for _ in range(50):
        a, _g = leer_mpu()
        for e in "xyz":
            suma[e] += a[e]
        time.sleep_ms(20)
    return {e: suma[e] / 50 for e in "xyz"}


def angulo(a, b):
    if magnitud(a) < 0.05:
        return 0          # sin gravedad medible (caída libre)
    punto = sum(a[e] * b[e] for e in "xyz")
    coseno = punto / (magnitud(a) * magnitud(b))
    return math.degrees(math.acos(max(-1, min(1, coseno))))


def inclinaciones(a):
    """Ángulo de inclinación en X y en Y, en grados (respecto a la horizontal)."""
    en_x = math.degrees(math.atan2(a["x"], math.sqrt(a["y"] ** 2 + a["z"] ** 2)))
    en_y = math.degrees(math.atan2(a["y"], math.sqrt(a["x"] ** 2 + a["z"] ** 2)))
    return en_x, en_y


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
    if MOSTRAR_JSON:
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

print("Calibrando: no mueva la caja...")
referencia = calibrar()
ref_mag = magnitud(referencia)
ref_x, ref_y = inclinaciones(referencia)
print("Sistema listo")
print("=" * 50)
print("ALARMA SUENA SI:")
print("  Golpe        fuerza mayor a %.1f g" % UMBRAL_GOLPE_G)
print("  Vibración    varía más de %.2f g (%d veces en 0,3 s)" % (UMBRAL_VIBRACION_G, MUESTRAS_VIBRACION))
print("  Inclinación  más de %d grados en X o en Y (suena mientras dure)" % UMBRAL_INCLINACION)
print("  Caída libre  fuerza menor a %.1f g" % UMBRAL_CAIDA_G)
print("(En reposo la fuerza es 1.0 g y la inclinación 0 grados)")
print("=" * 50)
NOMBRES = {"normal": "normal", "vibracion": "VIBRACIÓN", "golpe": "GOLPE",
           "caida_libre": "CAÍDA LIBRE", "inclinacion": "INCLINACIÓN"}
pico = 0
ultimo_panel = time.ticks_ms()
agitadas = []
bajas = 0
ultimo = {}
ultimo_normal = time.ticks_ms()
fin_alarma = None
fuerte_activa = False
ultima_fuerte = None
incl_activa = False
ejes_activos = ""
sin_incl = 0

while True:
    try:
        accel, gyro = leer_mpu()
        total = magnitud(accel) / ref_mag   # 1.0 = caja en reposo
    except OSError:
        accel = gyro = total = None       # fallo de lectura del giroscopio

    if total is not None:
        ix, iy = inclinaciones(accel)
        inc_x, inc_y = ix - ref_x, iy - ref_y
    else:
        inc_x = inc_y = 0
    if total is not None and total > pico:
        pico = total

    bajas = bajas + 1 if total is not None and total < UMBRAL_CAIDA_G else 0
    golpe = total is not None and total > UMBRAL_GOLPE_G

    # Vibración: varias lecturas agitadas en poco tiempo
    if total is None or bajas or golpe:
        agitadas = []
    else:
        agitadas = (agitadas + [abs(total - 1) > UMBRAL_VIBRACION_G])[-VENTANA:]
    vibrando = sum(agitadas) >= MUESTRAS_VIBRACION

    # Inclinación: solo se calcula con la caja relativamente estable
    inclinado = (total is not None and 0.7 < total < 1.4
                 and (abs(inc_x) > UMBRAL_INCLINACION or abs(inc_y) > UMBRAL_INCLINACION))
    ejes = "X y Y" if abs(inc_x) > UMBRAL_INCLINACION and abs(inc_y) > UMBRAL_INCLINACION else ("X" if abs(inc_x) > UMBRAL_INCLINACION else "Y")

    if bajas >= MUESTRAS_CAIDA:
        tipo = "caida_libre"
    elif golpe:
        tipo = "golpe"
    elif vibrando:
        tipo = "vibracion"
    elif inclinado:
        tipo = "inclinacion"
    else:
        tipo = "normal"

    ahora = time.ticks_ms()

    # Inclinación: el sonido B suena sin parar mientras supere el límite
    if inclinado:
        sin_incl = 0
        if not incl_activa:
            incl_activa = True
            sonido_fuerte()
            ejes_activos = ejes
            print(">>> ALARMA FUERTE: inclinación en %s (X %d, Y %d grados) - suena hasta enderezar" % (ejes, inc_x, inc_y))
        elif ejes != ejes_activos:
            ejes_activos = ejes       # cambia el eje, pero el sonido NO se interrumpe
            print("    Inclinación ahora en %s (X %d, Y %d grados)" % (ejes, inc_x, inc_y))
    else:
        sin_incl += 1
        if incl_activa and sin_incl >= 3:      # 3 lecturas seguidas sin inclinación
            incl_activa = False
            print("--- Inclinación normal: alarma detenida")
            if not fuerte_activa:
                silencio()

    if tipo == "normal":
        enviar = time.ticks_diff(ahora, ultimo_normal) >= ENVIO_NORMAL_MS
        if enviar:
            ultimo_normal = ahora
    else:
        enviar = tipo not in ultimo or time.ticks_diff(ahora, ultimo[tipo]) >= ESPERA_REPETIR_MS
        if enviar:
            ultimo[tipo] = ahora
            if not fuerte_activa and not incl_activa:
                sonido_suave()
                fin_alarma = time.ticks_add(ahora, ALARMA_MS)
            print(">>> ALARMA: %s | fuerza %.2f g | inclinación X %d, Y %d grados" % (NOMBRES[tipo], total or 0, inc_x, inc_y))

    # Golpe fuerte: fuerza de 3 g o más (el sonido B dura ALARMA_FUERTE_MS)
    fuerte = total is not None and total >= UMBRAL_FUERTE_G
    if fuerte and (ultima_fuerte is None or time.ticks_diff(ahora, ultima_fuerte) >= ESPERA_REPETIR_MS):
        ultima_fuerte = ahora
        fuerte_activa = True
        sonido_fuerte()
        fin_alarma = time.ticks_add(ahora, ALARMA_FUERTE_MS)
        print(">>> ALARMA FUERTE: golpe de %.2f g" % total)

    if (fuerte_activa or incl_activa) and SONIDO_FUERTE == "pulsos":
        buzzer.value((ahora // 150) % 2)

    if fin_alarma is not None and time.ticks_diff(ahora, fin_alarma) >= 0:
        fin_alarma = None
        fuerte_activa = False
        if not incl_activa:
            silencio()

    if MOSTRAR_PANEL and time.ticks_diff(ahora, ultimo_panel) >= PANEL_MS:
        ultimo_panel = ahora
        print("Fuerza máx: %.2f g | Inclinación X: %3d | Y: %3d grados | %s" % (pico, inc_x, inc_y, NOMBRES[tipo]))
        pico = 0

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
