"""Prueba cada componente por separado. Ejecutar desde Thonny con F5."""
from machine import Pin, I2C
import time

led = Pin(23, Pin.OUT)
buzzer = Pin(18, Pin.OUT, value=0)
vibracion = Pin(27, Pin.IN)
inclinacion = Pin(26, Pin.IN)

print("1) LED encendido 5 s")
led.on()
time.sleep(5)
led.off()

print("2) Buzzer: 2 pitidos")
for _ in range(2):
    buzzer.on()
    time.sleep(0.3)
    buzzer.off()
    time.sleep(0.3)

print("3) Buscando el giroscopio (debe salir 0x68 o 0x69)")
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
print("   Encontrado:", [hex(d) for d in i2c.scan()])

print("4) Mueva e incline los sensores. Detener con Ctrl + C")
anterior = None
while True:
    actual = (vibracion.value(), inclinacion.value())
    if actual != anterior:
        print("   vibracion =", actual[0], "| inclinacion =", actual[1])
        anterior = actual
    time.sleep_ms(5)