import random

import pytest

import simulador
from mpu6050 import MPU6050
from reglas import EJE_TORSION, Evaluador

QUIETO = (0, 0, 1)


def ultimo(evaluador, giro, aceleracion=QUIETO, veces=10):
    for _ in range(veces):
        resultado = evaluador.evaluar(aceleracion, giro)
    return resultado


@pytest.mark.parametrize(
    "giro, aceleracion, esperado",
    [
        ((90, 5, 5), QUIETO, ("verde", "bien")),
        ((200, 5, 5), QUIETO, ("amarillo", "rapido")),
        ((90, 5, 5), (0, 1.8, 0), ("amarillo", "rapido")),
        ((20, 5, 5), QUIETO, ("amarillo", "lento")),
        ((90, -40, 5), QUIETO, ("rojo", "muneca")),
        ((1, 1, 1), QUIETO, ("azul", "reposo")),
    ],
)
def test_colores(giro, aceleracion, esperado):
    assert ultimo(Evaluador("supinacion"), giro, aceleracion) == esperado


@pytest.mark.parametrize("agarre, eje", EJE_TORSION.items())
def test_cada_agarre_vigila_su_eje(agarre, eje):
    giro = [0, 0, 0]
    giro[eje] = 60
    assert ultimo(Evaluador(agarre), giro) == ("rojo", "muneca")


def test_el_cambio_de_sentido_no_es_lento():
    e = Evaluador()
    ultimo(e, (90, 0, 0))
    assert e.evaluar(QUIETO, (0, 0, 0)) == ("verde", "bien")


def test_no_pasa_a_verde_en_medio_de_un_movimiento_rapido():
    e = Evaluador()
    ultimo(e, (200, 0, 0))
    assert e.evaluar(QUIETO, (0, 0, 0)) == ("amarillo", "rapido")


def test_agarre_desconocido():
    with pytest.raises(ValueError):
        Evaluador("otro")


def test_lectura_del_sensor():
    class I2C:
        escritos = []

        def writeto_mem(self, direccion, registro, datos):
            self.escritos.append(registro)

        def readfrom_mem_into(self, direccion, registro, bufer):
            valores = [16384, -16384, 0, 0, 131, -1310, 0]
            bufer[:] = b"".join(v.to_bytes(2, "big", signed=True) for v in valores)

    sensor = MPU6050(I2C())
    assert I2C.escritos[0] == 0x6B
    assert sensor.leer() == ((1, -1, 0), (1, -10, 0))


def test_el_simulador_recorre_todos_los_estados():
    azar, evaluador = random.Random(1), Evaluador()
    n = simulador.SEGUNDOS_POR_TRAMO
    for i, (nombre, *_) in enumerate(simulador.TRAMOS):
        motivos = [evaluador.evaluar(*simulador.lectura(i * n + j / 10, azar))[1] for j in range(n * 10)]
        # Se ignora el primer segundo: la ventana aún recuerda el tramo anterior.
        assert nombre in motivos[10:]
        if nombre in ("bien", "reposo"):
            assert set(motivos[11:]) == {nombre}
        if nombre == "lento":  # al cambiar de sentido, la muñeca queda casi quieta
            assert set(motivos[11:]) <= {"lento", "reposo"}
