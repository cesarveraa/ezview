"""Imita a la pulsera para probar EzView sin el hardware.

    EZVIEW_CLAVE=... python simulador.py
"""

import argparse
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "pulsera"))
from reglas import Evaluador  # noqa: E402

# Cada tramo dura 8 segundos: (nombre, segundos por repetición, torsión de la muñeca en °/s)
TRAMOS = [("bien", 3.6, 6), ("rapido", 1.4, 6), ("muneca", 3.6, 60), ("lento", 18, 3), ("reposo", 0, 0)]
SEGUNDOS_POR_TRAMO = 8
RECORRIDO = 130  # grados que recorre el codo


def lectura(segundo, azar):
    """Aceleración y giro de un curl con agarre supino en ese segundo."""
    _, duracion, torsion = TRAMOS[int(segundo // SEGUNDOS_POR_TRAMO) % len(TRAMOS)]
    ruido = lambda escala: azar.gauss(0, escala)  # noqa: E731
    if not duracion:
        return (ruido(0.01), ruido(0.01), 1 + ruido(0.01)), (ruido(1), ruido(1), ruido(1))
    fase = 2 * math.pi * segundo / duracion
    angulo = math.radians(RECORRIDO / 2 * (1 - math.cos(fase)))
    velocidad = RECORRIDO / 2 * math.sin(fase) * 2 * math.pi / duracion
    aceleracion = (math.sin(angulo) + ruido(0.02), ruido(0.02), math.cos(angulo) + ruido(0.02))
    return aceleracion, (velocidad + ruido(1), torsion * math.sin(fase) + ruido(1), ruido(1))


def main():
    p = argparse.ArgumentParser(description="Simula la pulsera de EzView")
    p.add_argument("--servidor", default="http://127.0.0.1:8000")
    p.add_argument("--segundos", type=int, default=0, help="0: hasta pulsar Ctrl+C")
    args = p.parse_args()
    clave = os.environ.get("EZVIEW_CLAVE")
    if not clave:
        sys.exit("Falta la clave de la pulsera en la variable EZVIEW_CLAVE.")

    azar, evaluador = random.Random(), Evaluador("supinacion")
    print("Enviando lecturas simuladas. Ctrl+C para terminar.")
    segundo = 0
    while not args.segundos or segundo < args.segundos:
        lote = []
        for i in range(10):
            t = segundo + i / 10
            aceleracion, giro = lectura(t, azar)
            color, motivo = evaluador.evaluar(aceleracion, giro)
            lote.append({"t": int(t * 1000), "aceleracion": aceleracion, "giro": giro, "color": color, "motivo": motivo})
        time.sleep(1)
        pedido = urllib.request.Request(
            args.servidor + "/api/lecturas",
            json.dumps({"lecturas": lote}).encode(),
            {"Content-Type": "application/json", "X-Clave-Pulsera": clave},
        )
        try:
            urllib.request.urlopen(pedido, timeout=5).close()
        except urllib.error.HTTPError as e:
            sys.exit(f"El servidor rechazó las lecturas ({e.code}). Revisa la clave.")
        except OSError as e:
            sys.exit(f"No se pudo conectar con {args.servidor}: {e}")
        segundo += 1


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
