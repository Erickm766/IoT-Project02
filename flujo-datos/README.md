# Flujo en streaming: MQTT → Kafka → MongoDB

```
ESP32 / simulador ──MQTT──► Mosquitto ──► mqtt_a_kafka.py ──► Kafka "eventos-carga" ──► kafka_a_mongo.py ──► MongoDB iot_carga.eventos_crudos
```

MongoDB es el Staging Area: guarda los mensajes **tal como llegan** (con sus errores) más un campo `_recibido` con la fecha de recepción, el tópico MQTT y el offset de Kafka. La limpieza la hace el ETL.

## Levantarlo (Windows, con Docker Desktop abierto)

1. Copiar `.env.example` como `.env` y poner contraseñas (el `.env` **nunca** se sube).
2. Crear el usuario de MQTT (una sola vez):
   ```
   docker run --rm -v "%cd%/mosquitto:/m" eclipse-mosquitto:2 mosquitto_passwd -c -b /m/passwd iotcarga LA_CLAVE
   ```
3. `docker compose up -d`
4. `python -m pip install -r requirements.txt`
5. En dos terminales: `python mqtt_a_kafka.py` y `python kafka_a_mongo.py`
6. Probar: `python probar_publicar.py 20` (publica 20 eventos del simulador).
7. Opcional: `python cargar_jsonl_a_mongo.py ../datos/datos_simulados.jsonl` mete los 1200 datos de ejemplo.

## Datos de conexión (los valores reales se pasan por privado)

| Servicio | Host | Puerto | Dato |
|---|---|---|---|
| MQTT (Mosquitto) | IP del servidor | 1883 | usuario `iotcarga`, tópico `carga/caja-01/eventos` |
| Kafka | IP del servidor | 9092 | tópico `eventos-carga` |
| MongoDB | IP del servidor | 27017 | base `iot_carga`, colección `eventos_crudos` |

## En AWS

El mismo flujo corre en una EC2 (Ubuntu 24.04, t3.small, us-east-1):

1. Crear la instancia con `aws/instalar_servidor.sh` como *user data* (instala Docker, Python y 2 GB de swap).
2. Grupo de seguridad: 1883 (MQTT) abierto; 22 (SSH) y 27017 (MongoDB) solo para IPs del equipo. Kafka (9092) no se expone: los puentes corren en el mismo servidor.
3. Copiar esta carpeta a `/opt/iot-carga`, poner el `.env` real y `docker compose up -d`.
4. Los puentes quedan como servicios de systemd (`mqtt_a_kafka` y `kafka_a_mongo`), así arrancan solos si el servidor se reinicia.

La IP y las contraseñas se pasan por privado. Después de la entrega, apagar la instancia para que no genere costos.
