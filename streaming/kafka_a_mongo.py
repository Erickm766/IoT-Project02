"""Puente 2: lee el tópico de Kafka y guarda cada mensaje en MongoDB (Staging Area).

Kafka "eventos-carga" --> [este script] --> MongoDB  iot_carga.eventos_crudos
Se guarda el JSON tal cual llega (con sus errores) más metadatos de recepción,
porque la limpieza le toca al ETL hacia el Data Warehouse.
"""
import os
import json
from datetime import datetime, timezone

from kafka import KafkaConsumer
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

KAFKA_SERVER = os.getenv("KAFKA_SERVER", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "eventos-carga")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DATABASE = os.getenv("MONGO_DATABASE", "iot_carga")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "eventos_crudos")

coleccion = MongoClient(MONGO_URI)[MONGO_DATABASE][MONGO_COLLECTION]

consumidor = KafkaConsumer(
    KAFKA_TOPIC,
    bootstrap_servers=KAFKA_SERVER,
    group_id="guardar-en-mongo",
    auto_offset_reset="earliest",   # si el script estuvo apagado, recupera lo pendiente
)

print(f"Escuchando Kafka '{KAFKA_TOPIC}' -> MongoDB {MONGO_DATABASE}.{MONGO_COLLECTION}")
try:
    for registro in consumidor:
        texto = registro.value.decode("utf-8", errors="replace")
        try:
            documento = json.loads(texto)
            if not isinstance(documento, dict):
                raise ValueError("no es un objeto JSON")
        except ValueError:
            documento = {"mensaje_invalido": texto}
        documento["_recibido"] = {
            "fecha": datetime.now(timezone.utc),
            "mqtt_topic": registro.key.decode() if registro.key else None,
            "kafka_offset": registro.offset,
        }
        coleccion.insert_one(documento)
        print(f"Kafka -> Mongo | offset {registro.offset} | {documento.get('tipo_evento')}")
except KeyboardInterrupt:
    print("\nConsumidor detenido.")
finally:
    consumidor.close()
