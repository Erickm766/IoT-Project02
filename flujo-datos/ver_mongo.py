"""Consulta rápida al Staging Area en MongoDB: cuántos eventos hay y el último que llegó.

Uso: python ver_mongo.py   (lee MONGO_URI del .env)
"""
import os
import pprint

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()
coleccion = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))[
    os.getenv("MONGO_DATABASE", "iot_carga")][os.getenv("MONGO_COLLECTION", "eventos_crudos")]

en_vivo = {"_recibido.kafka_offset": {"$exists": True}}
print(f"Base: {coleccion.database.name}  Coleccion: {coleccion.name}")
print("Total de documentos:", coleccion.count_documents({}))
print("Llegaron en vivo por MQTT -> Kafka:", coleccion.count_documents(en_vivo))
por_tipo = coleccion.aggregate([{"$group": {"_id": "$tipo_evento", "n": {"$sum": 1}}},
                                {"$sort": {"n": -1}}, {"$limit": 6}])
print("Por tipo de evento:", {d["_id"]: d["n"] for d in por_tipo})
print("\nUltimo documento recibido:")
pprint.pprint(coleccion.find_one(en_vivo, {"_id": 0}, sort=[("_id", -1)]), width=110)
