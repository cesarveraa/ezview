"""Programa de la pulsera: ESP32 con MicroPython, MPU6050 y un LED RGB."""

import time

import network
import urequests
from machine import I2C, Pin

import config
from mpu6050 import MPU6050
from reglas import LUCES, Evaluador

PERIODO_MS = 100
LECTURAS_POR_ENVIO = 10
ESPERA_SIN_SERVIDOR_MS = 5000  # cada intento fallido detiene la luz hasta 2 segundos
MAX_PENDIENTES = 50  # si se corta la red, guarda solo los últimos 5 segundos

luces = [Pin(n, Pin.OUT) for n in (18, 19, 23)]  # rojo, verde, azul
sensor = MPU6050(I2C(0, scl=Pin(22), sda=Pin(21), freq=400_000))
evaluador = Evaluador(config.AGARRE)
wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect(config.WIFI_NOMBRE, config.WIFI_CLAVE)

pendientes = []
siguiente = reintento = time.ticks_ms()

while True:
    aceleracion, giro = sensor.leer()
    color, motivo = evaluador.evaluar(aceleracion, giro)
    for pin, valor in zip(luces, LUCES[color]):
        pin.value(valor)

    pendientes.append(
        {
            "t": time.ticks_ms(),
            "aceleracion": [round(v, 3) for v in aceleracion],
            "giro": [round(v, 2) for v in giro],
            "color": color,
            "motivo": motivo,
        }
    )
    pendientes = pendientes[-MAX_PENDIENTES:]

    # La luz funciona aunque no haya red.
    toca_enviar = len(pendientes) >= LECTURAS_POR_ENVIO and time.ticks_diff(time.ticks_ms(), reintento) >= 0
    if toca_enviar and wifi.isconnected():
        enviado = False
        try:
            respuesta = urequests.post(
                config.SERVIDOR + "/api/lecturas",
                json={"lecturas": pendientes},
                headers={"X-Clave-Pulsera": config.CLAVE_PULSERA},
                timeout=2,
            )
            enviado = respuesta.status_code == 200
            if not enviado:
                print("El servidor respondió", respuesta.status_code)
            respuesta.close()
        except OSError as error:
            print("Sin conexión con el servidor:", error)
        if enviado:
            pendientes = []
        else:
            reintento = time.ticks_add(time.ticks_ms(), ESPERA_SIN_SERVIDOR_MS)

    siguiente = time.ticks_add(siguiente, PERIODO_MS)
    espera = time.ticks_diff(siguiente, time.ticks_ms())
    if espera > 0:
        time.sleep_ms(espera)
    else:
        siguiente = time.ticks_ms()
