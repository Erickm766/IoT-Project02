"""Puente 1: escucha el bróker MQTT y reenvía cada mensaje a Kafka.

ESP32 / simulador --MQTT--> [este script] --Kafka--> tópico "eventos-carga"
"""
import os
import json

import paho.mqtt.client as mqtt
from kafka import KafkaProducer
from dotenv import load_dotenv

load_dotenv()

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "carga/+/eventos")   # + = cualquier caja

KAFKA_SERVER = os.getenv("KAFKA_SERVER", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "eventos-carga")

productor = KafkaProducer(bootstrap_servers=KAFKA_SERVER)


def al_conectar(cliente, userdata, flags, codigo, properties):
    if codigo == 0:
        print(f"Conectado a MQTT {MQTT_HOST}:{MQTT_PORT}, escuchando '{MQTT_TOPIC}'")
        cliente.subscribe(MQTT_TOPIC, qos=1)
    else:
        print(f"No se pudo conectar a MQTT: {codigo}")


def al_recibir(cliente, userdata, msg):
    # Se reenvía el mensaje tal cual: la limpieza la hace el ETL (Staging Area = datos crudos).
    # La llave es el tópico, así los mensajes de una misma caja quedan en orden.
    productor.send(KAFKA_TOPIC, key=msg.topic.encode(), value=msg.payload)
    try:
        tipo = json.loads(msg.payload).get("tipo_evento")
    except (ValueError, AttributeError):
        tipo = "JSON inválido"
    print(f"MQTT -> Kafka | {msg.topic} | {tipo}")


cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="puente-mqtt-kafka")
if MQTT_USER:
    cliente.username_pw_set(MQTT_USER, MQTT_PASSWORD)
cliente.on_connect = al_conectar
cliente.on_message = al_recibir
cliente.connect(MQTT_HOST, MQTT_PORT)

try:
    cliente.loop_forever()
except KeyboardInterrupt:
    print("\nPuente detenido.")
finally:
    productor.flush()
    productor.close()
