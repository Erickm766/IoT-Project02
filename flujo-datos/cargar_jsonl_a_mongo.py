"""Carga datos_simulados.jsonl directo a MongoDB, para que el ETL tenga datos de prueba.

Uso: python cargar_jsonl_a_mongo.py ../datos/datos_simulados.jsonl
"""
import os
import sys
import json
from datetime import datetime, timezone

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

if len(sys.argv) > 1:
    ruta = sys.argv[1]
else:
    ruta = next(p for p in ("../datos/datos_simulados.jsonl", "../datos_simulados.jsonl") if os.path.exists(p))
coleccion = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))[
    os.getenv("MONGO_DATABASE", "iot_carga")][os.getenv("MONGO_COLLECTION", "eventos_crudos")]

documentos = []
with open(ruta, encoding="utf-8") as archivo:
    for linea in archivo:
        if linea.strip():
            doc = json.loads(linea)
            doc["_recibido"] = {"fecha": datetime.now(timezone.utc), "fuente": "carga_jsonl"}
            documentos.append(doc)

coleccion.insert_many(documentos)
print(f"Insertados {len(documentos)} documentos. Total en la colección: {coleccion.count_documents({})}")
