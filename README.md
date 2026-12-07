# Monitoreo de Integridad de Carga Crítica

Caja inteligente que monitorea golpes, vibraciones, caídas e inclinaciones de una carga delicada durante su transporte. Avisa en el momento con un buzzer y un LED, y envía los eventos por Wi-Fi para analizar en qué rutas se maltrata más la carga.

**Curso:** ITIEL-11 Internet de las Cosas · **Profesor:** Jorge Ruiz
**Universidad Técnica Nacional, Sede del Pacífico** · **Entrega:** 7 de diciembre de 2026

## Integrantes

| Integrante | Área |
|---|---|
| Ana Paula Zúñiga Cortes | Documento escrito |
| Erick Murillo Barrantes | Maqueta virtual, montaje, código del ESP32 y simulador |
| Sebastián Rodríguez Mesén | Conexiones, nube y flujo de datos |
| Dylan Jafet Diaz Valenciano | Data Warehouse, ETL, reporte y apoyo |

## Cómo funciona

```
ESP32 (datos reales) ──┐
                       ├─► MQTT ─► Kafka ─► MongoDB ─► (ETL) ─► MySQL / PostgreSQL ─► Power BI
Simulador (datos       │            (Staging Area)               (Data Warehouse)     (reporte)
sintéticos) ───────────┘
```

Los dos orígenes envían el **mismo formato de mensaje** y se distinguen por el campo `origen`.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `main.py`, `pruebas.py`, `secretos.py` | Código del dispositivo físico (MicroPython en ESP32) |
| `simulador.py` | Simulador de datos en Python |
| `datos_simulados.jsonl` | Datos simulados de ejemplo (1 200 mensajes) |
| `flujo-datos/` | Infraestructura y puentes en AWS (`Mosquitto → Kafka → MongoDB`) |

Archivos principales:

| Archivo | Para qué sirve | Dónde se ejecuta |
|---|---|---|
| `main.py` | Programa de la caja: lee el sensor, activa alarmas y publica eventos | En el ESP32 |
| `pruebas.py` | Prueba LED, buzzer y MPU6050 antes de usar `main.py` | En el ESP32, desde Thonny |
| `secretos.py` | Datos de Wi-Fi y MQTT | En el ESP32 (**subir siempre vacío a GitHub**) |
| `simulador.py` | Genera eventos de caída libre, vibración, golpe e inclinación, con errores a propósito | En una computadora, con Python |
| `flujo-datos/` | Contenedores Docker, puentes `mqtt_a_kafka.py` / `kafka_a_mongo.py` y scripts de prueba | En AWS EC2 / computadora |

## Hardware

| Componente | Función |
|---|---|
| ESP32 | Controlador principal y envío de datos por Wi-Fi |
| MPU6050 (GY-521) | Acelerómetro y giroscopio: mide golpes, vibración, caída e inclinación |
| Módulo buzzer activo (3 pines) | Alarma sonora |
| LED con resistencia | Indica alarma grave |
| Breadboard y cables | Montaje del circuito |

### Conexiones

| Componente | Pin del componente | Pin del ESP32 |
|---|---|---|
| MPU6050 | VCC | 3V3 |
| MPU6050 | GND | GND |
| MPU6050 | SDA | D21 |
| MPU6050 | SCL | D22 |
| Buzzer | S | D18 |
| Buzzer | − | GND |
| Buzzer | Centro | Sin conectar |
| LED | Ánodo (pata larga), por una resistencia | D23 |
| LED | Cátodo (pata corta) | GND |

> El MPU6050 debe quedar **firmemente sujeto** a la caja y no sobre espuma, porque amortigua el movimiento.

## Cómo usarlo

### ESP32

1. Instalar [Thonny](https://thonny.org/) y conectar el ESP32 por USB.
2. Elegir abajo a la derecha **MicroPython (ESP32)** y el puerto COM. Si la placa no tiene MicroPython, usar *Install or update MicroPython* (familia ESP32, variante ESP32 / WROOM).
3. Abrir `pruebas.py` y presionar **F5** para verificar los componentes.
4. Para la caja, guardar `main.py` y `secretos.py` **en el dispositivo MicroPython** y ejecutar `main.py`.
5. Esperar a que diga `Sistema listo` **sin mover la caja**: en ese momento toma su posición de referencia.

En `main.py`, `USAR_WIFI = False` solo muestra los eventos en la consola. Para enviarlos por MQTT, completar `secretos.py` (solo en el ESP32) y poner `USAR_WIFI = True`.

### Simulador

```
pip install paho-mqtt python-dotenv
python simulador.py
```

- Con `USAR_MQTT = False` (por defecto) solo muestra y guarda los mensajes.
- Con `MODO_HISTORICO = True` (o `--historico`) genera varios días de datos en `datos_simulados.jsonl`, sin esperas.
- Para publicar en el bróker, copiar `.env.example` como `.env` con las credenciales reales (o definir `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER` y `MQTT_PASSWORD` en el entorno) y ejecutar `python simulador.py --mqtt` (o poner `USAR_MQTT = True`).

## Cuándo suena la alarma

| Evento | Condición | Buzzer | LED |
|---|---|---|---|
| Vibración | Varias lecturas seguidas se alejan más de 0,15 g de lo normal | Sonido A, 0,5 s | Apagado |
| Golpe leve | Fuerza mayor a 1,8 g | Sonido A, 0,5 s | Apagado |
| Caída libre | Fuerza menor a 0,4 g en 3 lecturas seguidas | Sonido A, 0,5 s | Apagado |
| **Golpe fuerte** | Fuerza de 3,0 g o más | **Sonido B, 2 s** | **Encendido** |
| **Inclinación** | Más de 25° en X o en Y | **Sonido B, sin parar mientras dure** | **Encendido mientras dure** |

- **Sonido A:** nivel alto fijo. **Sonido B:** tono PWM de 2 kHz. Si el B no se oye, cambiar `SONIDO_FUERTE` a `"pulsos"` en `main.py`.
- La fuerza se mide en veces la gravedad de reposo: 1,0 g es la caja quieta.
- La inclinación se mide respecto a la posición inicial (calibración al encender).
- Los umbrales están al inicio de `main.py` y son **provisionales**: se ajustan con pruebas.

## Formato de los mensajes

```json
{
  "device_id": "caja-01",
  "ruta": "Ruta-A",
  "timestamp": "2026-12-05T11:02:00-06:00",
  "origen": "real",
  "tipo_evento": "golpe",
  "accel_g": {"x": 0.1, "y": 0.2, "z": 3.4},
  "gyro_dps": {"x": 5.0, "y": 1.2, "z": 0.4},
  "vibracion": 0,
  "inclinacion": 0
}
```

| Campo | Descripción |
|---|---|
| `device_id` | Identificador de la caja |
| `ruta` | Ruta asignada de forma configurada o simulada |
| `timestamp` | Fecha y hora del evento (ISO 8601, hora de Costa Rica) |
| `origen` | `real` o `simulado` |
| `tipo_evento` | `normal`, `vibracion`, `golpe`, `caida_libre` o `inclinacion` |
| `accel_g` | Aceleración en x, y, z, en g |
| `gyro_dps` | Velocidad angular en x, y, z, en grados por segundo |
| `vibracion` | 1 si se detecta vibración; 0 si no |
| `inclinacion` | 1 si hay inclinación sobre el límite; 0 si no |

Si el ESP32 no tiene Wi-Fi o no pudo sincronizar la hora, `timestamp` va como `null`.

## Datos simulados

`datos_simulados.jsonl` contiene 1 200 mensajes de 30 días en tres rutas. Cerca del 10 % trae **errores a propósito** (campos faltantes o nulos, texto sucio, valores imposibles y datos contradictorios) para probar la limpieza del ETL. Las diferencias entre rutas las define el simulador, así que **no son datos reales**.

## Estado del proyecto

- [x] Maqueta virtual en Tinkercad (por subir al repositorio)
- [x] Montaje del artefacto y código del ESP32
- [x] Simulador en Python y datos de ejemplo
- [x] Flujo MQTT → Kafka → MongoDB en AWS (probado con simulador en `flujo-datos/`)
- [ ] Conexión del ESP32 físico al bróker MQTT (`origen: "real"`)
- [ ] ETL a MySQL / PostgreSQL
- [ ] Reporte en Power BI
- [ ] Prueba completa del sistema
- [ ] Documento final

## Limitantes

- El MPU6050 se usa **sin soldar los pines**, lo que puede causar mal contacto. 
- No hay módulo GPS: la ruta de cada evento se asigna de forma configurada o simulada.
- Sin cobertura Wi-Fi, el prototipo no envía datos.
- Los umbrales no se validaron en condiciones reales de transporte.

## Seguridad

- **Credenciales fuera de GitHub:** los archivos `.env` y `flujo-datos/mosquitto/passwd` están ignorados por `.gitignore`; `secretos.py` debe mantenerse vacío en el repositorio y completarse únicamente en el ESP32 o en local sin subirlo.
- **Autenticación en Mosquitto y MongoDB:** el bróker MQTT deshabilita conexiones anónimas (`allow_anonymous false`) y MongoDB requiere usuario y contraseña.
- **Puertos restringidos en AWS:** solo el puerto `1883` (MQTT) está abierto para los dispositivos; `22` (SSH) y `27017` (MongoDB) se restringen a las IPs del equipo, y Kafka (`9092`) permanece interno en el servidor.

