"""Lectura del acelerómetro y giroscopio MPU6050 por I2C."""


def _con_signo(alto, bajo):
    valor = alto << 8 | bajo
    return valor - 65536 if valor & 0x8000 else valor


class MPU6050:
    def __init__(self, i2c, direccion=0x68):
        self.i2c = i2c
        self.direccion = direccion
        self.bufer = bytearray(14)
        for registro, valor in (
            (0x6B, 0x00),  # despertar
            (0x19, 0x04),  # 200 lecturas por segundo
            (0x1A, 0x01),  # filtro de ruido
            (0x1B, 0x00),  # giroscopio: ±250 °/s
            (0x1C, 0x00),  # acelerómetro: ±2 g
        ):
            i2c.writeto_mem(direccion, registro, bytes([valor]))

    def leer(self):
        """Devuelve aceleración en g y giro en °/s, cada uno como (x, y, z)."""
        self.i2c.readfrom_mem_into(self.direccion, 0x3B, self.bufer)
        d = self.bufer
        n = [_con_signo(d[i], d[i + 1]) for i in range(0, 14, 2)]
        # n[3] es la temperatura del sensor
        return tuple(v / 16384 for v in n[:3]), tuple(v / 131 for v in n[4:])
