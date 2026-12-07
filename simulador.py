"""Simulador de la caja de carga crítica: inventa eventos y los publica por MQTT."""
import argparse
import json
import os
import random
import time
from datetime import datetime, timedelta, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
    load_dotenv()
except ImportError:
    pass

# ---------- CONFIGURACIÓN ----------
USAR_MQTT = False       # O usar: python simulador.py --mqtt
BROKER = os.getenv("MQTT_HOST", "localhost")
PUERTO = int(os.getenv("MQTT_PORT", "1883"))
USUARIO = os.getenv("MQTT_USER")        # nunca escribir contraseñas en el código
CLAVE = os.getenv("MQTT_PASSWORD")
TOPIC = os.getenv("MQTT_TOPIC", "carga/caja-01/eventos")
CANTIDAD = 50                           # mensajes a generar
PAUSA = 1                               # segundos entre mensajes
PROB_ERROR = 0.10                       # 10 % de mensajes con problemas

# Modo histórico: genera varios días de golpe, sin esperar, para el reporte y la proyección
MODO_HISTORICO = False
DIAS = 30                               # días hacia atrás desde hoy
EVENTOS_POR_DIA = 40                    # mensajes por día (entre 6:00 y 20:00)

RUTA_DATOS = os.path.join(BASE_DIR, "datos", "datos_simulados.jsonl")
ARCHIVO_SALIDA = RUTA_DATOS if os.path.isdir(os.path.join(BASE_DIR, "datos")) else os.path.join(BASE_DIR, "datos_simulados.jsonl")

ZONA_CR = timezone(timedelta(hours=-6))
TIPOS = ["normal", "vibracion", "golpe", "caida_libre", "inclinacion"]
# Probabilidad de cada tipo según la ruta (así el reporte muestra diferencias)
RUTAS = {
    "Ruta-A": [80, 8, 5, 2, 5],
    "Ruta-B": [60, 25, 8, 2, 5],
    "Ruta-C": [55, 10, 15, 10, 10],
}


def ejes(x, y, z):
    return {"x": round(x, 2), "y": round(y, 2), "z": round(z, 2)}


def ruido(amplitud):
    return random.uniform(-amplitud, amplitud)


def generar_evento(momento=None):
    ruta = random.choice(list(RUTAS))
    tipo = random.choices(TIPOS, weights=RUTAS[ruta])[0]
    vibracion = inclinacion = 0

    # Caja en reposo: solo la gravedad (1 g) en el eje z
    accel = ejes(ruido(0.05), ruido(0.05), 1 + ruido(0.05))
    gyro = ejes(ruido(3), ruido(3), ruido(3))

    if tipo == "vibracion":
        accel = ejes(ruido(0.8), ruido(0.8), 1 + ruido(0.8))
        gyro = ejes(ruido(60), ruido(60), ruido(60))
        vibracion = 1
    elif tipo == "golpe":
        accel = ejes(ruido(3), ruido(3), random.uniform(2.5, 8))
        gyro = ejes(ruido(200), ruido(200), ruido(200))
        # Igual que main.py: un golpe se reporta como golpe, no como vibración
    elif tipo == "caida_libre":
        # En caída libre el acelerómetro marca casi 0 g
        accel = ejes(ruido(0.15), ruido(0.15), ruido(0.15))
        gyro = ejes(ruido(150), ruido(150), ruido(150))
    elif tipo == "inclinacion":
        # Más de 25 grados en X, en Y o en ambos (como main.py)
        eje = random.choice(["x", "y", "ambos"])
        signo = random.choice([-1, 1])
        if eje == "x":
            accel = ejes(signo * random.uniform(0.6, 0.9), ruido(0.1), random.uniform(0.45, 0.8))
        elif eje == "y":
            accel = ejes(ruido(0.1), signo * random.uniform(0.6, 0.9), random.uniform(0.45, 0.8))
        else:
            accel = ejes(signo * random.uniform(0.5, 0.65), random.choice([-1, 1]) * random.uniform(0.5, 0.65),
                         random.uniform(0.45, 0.65))
        gyro = ejes(ruido(40), ruido(40), ruido(10))
        inclinacion = 1

    return {
        "device_id": "caja-01",
        "ruta": ruta,
        "timestamp": (momento or datetime.now(ZONA_CR)).isoformat(timespec="seconds"),
        "origen": "simulado",
        "tipo_evento": tipo,
        "accel_g": accel,
        "gyro_dps": gyro,
        "vibracion": vibracion,
        "inclinacion": inclinacion,
    }


def ensuciar(evento):
    """Introduce a propósito un problema que el ETL deberá corregir."""
    error = random.choice(["faltante", "nulo", "texto", "fuera_rango", "discrepancia"])
    if error == "faltante":
        del evento[random.choice(["ruta", "accel_g", "gyro_dps", "tipo_evento"])]
    elif error == "nulo":
        evento[random.choice(["ruta", "timestamp", "vibracion"])] = None
    elif error == "texto":
        evento["tipo_evento"] = "  " + evento["tipo_evento"].upper() + " "
    elif error == "fuera_rango":
        evento["accel_g"]["z"] = 999.0          # imposible para el sensor
    elif error == "discrepancia":
        evento["vibracion"] = 1 - evento["vibracion"]   # contradice al tipo
    return evento


def conectar_mqtt():
    import paho.mqtt.client as mqtt
    if BROKER == "localhost" and not USUARIO:
        print("Aviso: usando MQTT en localhost sin usuario (revisa .env o variables de entorno).")
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if USUARIO:
        cliente.username_pw_set(USUARIO, CLAVE)
    cliente.connect(BROKER, PUERTO)
    cliente.loop_start()
    return cliente


def momentos_historicos():
    """Fechas y horas ordenadas de los últimos DIAS días, entre 6:00 y 20:00."""
    hoy = datetime.now(ZONA_CR).replace(hour=0, minute=0, second=0, microsecond=0)
    lista = []
    for dia in range(DIAS, 0, -1):
        inicio = hoy - timedelta(days=dia)
        for _ in range(EVENTOS_POR_DIA):
            lista.append(inicio + timedelta(seconds=random.randint(6 * 3600, 20 * 3600)))
    return sorted(lista)


def main(usar_mqtt=None, modo_historico=None, cantidad=None, pausa=None):
    usar_mqtt = USAR_MQTT if usar_mqtt is None else usar_mqtt
    modo_historico = MODO_HISTORICO if modo_historico is None else modo_historico
    cantidad = CANTIDAD if cantidad is None else cantidad
    pausa = PAUSA if pausa is None else pausa

    cliente = conectar_mqtt() if usar_mqtt else None
    try:
        if modo_historico:
            numero = 0
            with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as archivo:
                for numero, momento in enumerate(momentos_historicos(), 1):
                    evento = generar_evento(momento)
                    if random.random() < PROB_ERROR:
                        evento = ensuciar(evento)
                    mensaje = json.dumps(evento, ensure_ascii=False)
                    archivo.write(mensaje + "\n")
                    if cliente:
                        cliente.publish(TOPIC, mensaje, qos=1).wait_for_publish(timeout=5)
            print(f"Listo: {numero} mensajes de {DIAS} días en {ARCHIVO_SALIDA}")
            return
        with open(ARCHIVO_SALIDA, "a", encoding="utf-8") as archivo:
            for numero in range(1, cantidad + 1):
                evento = generar_evento()
                if random.random() < PROB_ERROR:
                    evento = ensuciar(evento)
                mensaje = json.dumps(evento, ensure_ascii=False)
                print(f"[{numero}] {mensaje}")
                archivo.write(mensaje + "\n")
                if cliente:
                    cliente.publish(TOPIC, mensaje, qos=1).wait_for_publish(timeout=5)
                time.sleep(pausa)
    except KeyboardInterrupt:
        print("\nSimulación detenida.")
    finally:
        if cliente:
            cliente.loop_stop()
            cliente.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Simulador de eventos de carga crítica.")
    parser.add_argument("--mqtt", action="store_true", help="Publica los eventos al bróker MQTT.")
    parser.add_argument("--historico", action="store_true", help="Genera el lote histórico en JSONL.")
    parser.add_argument("--cantidad", type=int, help="Cantidad de mensajes en modo en vivo.")
    parser.add_argument("--pausa", type=float, help="Segundos entre mensajes en modo en vivo.")
    args = parser.parse_args()
    main(
        usar_mqtt=True if args.mqtt else None,
        modo_historico=True if args.historico else None,
        cantidad=args.cantidad,
        pausa=args.pausa,
    )