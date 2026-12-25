"""Decide el color de la pulsera. No usa hardware: funciona igual en MicroPython y en Python."""

ACELERACION_MAX = 1.5  # g
GIRO_MAX = 150.0  # °/s: por encima, el movimiento es demasiado rápido
GIRO_LENTO = 30.0  # °/s: por debajo durante toda la ventana, demasiado lento
GIRO_REPOSO = 8.0  # °/s: por debajo durante toda la ventana, no hay ejercicio
TORSION_MAX = 25.0  # °/s de giro de la muñeca
VENTANA = 10  # lecturas: 1 segundo

# Eje del giroscopio que no debería moverse en cada agarre.
# Depende de cómo se coloca el sensor en la pulsera.
EJE_TORSION = {"martillo": 0, "supinacion": 1, "pronacion": 2}

ROJO, AMARILLO, VERDE, AZUL = "rojo", "amarillo", "verde", "azul"
LUCES = {ROJO: (1, 0, 0), AMARILLO: (1, 1, 0), VERDE: (0, 1, 0), AZUL: (0, 0, 1)}


class Evaluador:
    """Recibe una lectura cada 0,1 s y devuelve (color, motivo)."""

    def __init__(self, agarre="supinacion"):
        if agarre not in EJE_TORSION:
            raise ValueError("Agarre desconocido: " + str(agarre))
        self.eje = EJE_TORSION[agarre]
        self.giros = []

    def evaluar(self, aceleracion, giro):
        mayor = max(abs(g) for g in giro)
        self.giros.append(mayor)
        if len(self.giros) > VENTANA:
            self.giros.pop(0)
        # Al cambiar de subida a bajada la velocidad pasa por cero.
        # Por eso "rápido", "lento" y "reposo" miran el último segundo, no un instante.
        pico = max(self.giros)

        if pico < GIRO_REPOSO:
            return AZUL, "reposo"
        if abs(giro[self.eje]) > TORSION_MAX:
            return ROJO, "muneca"
        if pico > GIRO_MAX or max(abs(a) for a in aceleracion) > ACELERACION_MAX:
            return AMARILLO, "rapido"
        if len(self.giros) == VENTANA and pico < GIRO_LENTO:
            return AMARILLO, "lento"
        return VERDE, "bien"
