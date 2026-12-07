"""Prueba del flujo: publica N eventos del simulador de Erick al bróker MQTT.

Usa las funciones de simulador.py sin modificarlo. Uso: python probar_publicar.py 20
"""
import os
import sys
import json
import random

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(RAIZ, "simulador"), RAIZ]   # simulador/ o la raíz del repo
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from simulador import generar_evento, ensuciar, PROB_ERROR, TOPIC

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
load_dotenv(os.path.join(RAIZ, ".env"))
cantidad = int(sys.argv[1]) if len(sys.argv) > 1 else 20
host = os.getenv("MQTT_HOST", "localhost")
usuario = os.getenv("MQTT_USER")
if host == "localhost" and not usuario:
    print("Aviso: no se encontró .env con MQTT_HOST/MQTT_USER; intentando en localhost.")

cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="prueba-publicador")
if usuario:
    cliente.username_pw_set(usuario, os.getenv("MQTT_PASSWORD"))
cliente.connect(host, int(os.getenv("MQTT_PORT", "1883")))
cliente.loop_start()
for i in range(1, cantidad + 1):
    evento = generar_evento()
    if random.random() < PROB_ERROR:
        evento = ensuciar(evento)
    cliente.publish(TOPIC, json.dumps(evento, ensure_ascii=False), qos=1).wait_for_publish(timeout=5)
    print(f"[{i}] publicado en {TOPIC}: {evento.get('tipo_evento')}")
cliente.loop_stop()
cliente.disconnect()
