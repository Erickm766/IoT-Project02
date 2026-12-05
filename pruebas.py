"""Prueba LED, buzzer (sonidos A y B) y MPU6050. Ejecutar desde Thonny con F5."""
from machine import Pin, I2C, PWM
import math
import struct
import time

FRECUENCIA_HZ = 2000       # igual que en main.py

led = Pin(23, Pin.OUT, value=0)
buzzer = Pin(18, Pin.OUT, value=0)

print("1) LED encendido 3 s")
led.on()
time.sleep(3)
led.off()

print("2) Sonido A (nivel alto fijo, 1 s): se usa con vibración, golpe leve y caída")
buzzer.on()
time.sleep(1)
buzzer.off()
time.sleep(1)

print("3) Sonido B (tono PWM de %d Hz, 2 s) con LED: golpe de 3 g o inclinación" % FRECUENCIA_HZ)
led.on()
pwm = PWM(Pin(18), freq=FRECUENCIA_HZ, duty=512)
time.sleep(2)
pwm.deinit()
buzzer = Pin(18, Pin.OUT, value=0)
led.off()
print("   Si no se oyó, use SONIDO_FUERTE = \"pulsos\" en main.py")
time.sleep(1)

print("4) Buscando el MPU6050 (debe salir 0x68)")
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
encontrados = i2c.scan()
print("   Encontrado:", [hex(d) for d in encontrados])

if 0x68 not in encontrados:
    print("No se detecta el MPU6050: revise contacto, SDA (21) y SCL (22)")
else:
    i2c.writeto_mem(0x68, 0x6B, b"\x00")   # despertar
    i2c.writeto_mem(0x68, 0x1C, b"\x10")   # rango de 8 g

    def leer():
        x, y, z = struct.unpack(">3h", i2c.readfrom_mem(0x68, 0x3B, 6))
        return x / 4096, y / 4096, z / 4096

    def fuerza(a):
        return math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)

    def inclinaciones(a):
        en_x = math.degrees(math.atan2(a[0], math.sqrt(a[1] ** 2 + a[2] ** 2)))
        en_y = math.degrees(math.atan2(a[1], math.sqrt(a[0] ** 2 + a[2] ** 2)))
        return en_x, en_y

    print("5) Calibrando: no mueva la caja...")
    suma = [0, 0, 0]
    for _ in range(50):
        a = leer()
        suma = [suma[i] + a[i] for i in range(3)]
        time.sleep_ms(20)
    ref = [v / 50 for v in suma]
    ref_f = fuerza(ref)
    ref_x, ref_y = inclinaciones(ref)

    print("6) Mueva e incline la caja. Detener con Ctrl + C")
    print("   (en reposo: fuerza 1.0 g e inclinación 0 grados)")
    pico = 0
    ultimo = time.ticks_ms()
    while True:
        a = leer()
        pico = max(pico, fuerza(a) / ref_f)
        if time.ticks_diff(time.ticks_ms(), ultimo) >= 500:
            ix, iy = inclinaciones(a)
            print("   Fuerza máx: %.2f g | Inclinación X: %3d | Y: %3d grados" % (pico, ix - ref_x, iy - ref_y))
            pico = 0
            ultimo = time.ticks_ms()
        time.sleep_ms(20)