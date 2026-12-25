# EzView

Un entrenador para el curl de bíceps. Un brazalete con sensores te avisa con una luz si vas muy rápido o giras la muñeca, y una cámara cuenta las repeticiones y puntúa cada una.

| Puesto en el antebrazo | Encendido |
| :---: | :---: |
| <img src="docs/brazalete-puesto.jpg" alt="Brazalete blanco abrochado al antebrazo, con dos cajas negras" height="260"> | <img src="docs/brazalete-encendido.jpg" alt="Brazalete con la luz verde encendida" height="260"> |

## Estado

Es un proyecto universitario de mayo de 2025, pensado como complemento de [EzTo](https://github.com/ChristianMendozaa/ezto), un sistema de gestión de gimnasios que hice en equipo con [Christian Mendoza](https://github.com/ChristianMendozaa), [Jhulianna Tarqui](https://github.com/Jhuly1215), [Santiago Machicado](https://github.com/SantiagoMachicado) y [Jordan](https://github.com/JordanML28). El prototipo físico es el de las fotos.

En diciembre de 2026 lo retomé. Se agregó:

- Cuentas con contraseña, y cada persona ve solo sus datos.
- Una clave propia para cada pulsera.
- El análisis con cámara en la misma página que la pulsera.
- Un simulador, para probarlo sin el hardware.
- Pruebas automáticas.

**Lo que falta comprobar:** esta versión del programa de la pulsera se probó con lecturas simuladas, todavía no en el ESP32. El conteo por cámara se probó con movimientos simulados, no con personas entrenando. Los límites y el puntaje son reglas nuestras, no un criterio médico ni deportivo validado.

## Qué hace

![Panel con la cámara a la izquierda y la pulsera a la derecha](docs/panel.png)

*Captura con datos simulados.*

**La pulsera** revisa el movimiento 10 veces por segundo. La luz funciona aunque se corte el Wi-Fi.

| Luz | Significa |
| --- | --- |
| Verde | Buen movimiento |
| Amarilla | Muy rápido o muy lento |
| Roja | La muñeca está girando |
| Azul | En reposo |

**La cámara** mide el ángulo del codo y da un puntaje de 0 a 100 por repetición:

- **Recorrido (40 puntos):** estirar hasta 155° y flexionar hasta 50°.
- **Ritmo (30):** al menos 1,5 segundos por repetición.
- **Codo quieto (30):** el brazo no se separa más de 25° del torso.

Al terminar cada repetición dice en voz alta qué mejorar. Las medias repeticiones no cuentan.

## Cómo funciona

```mermaid
flowchart LR
    M["MPU6050<br>acelerómetro y giroscopio"] --> E["ESP32<br>decide el color"]
    E --> L["Luz LED"]
    E -->|"Wi-Fi, cada segundo"| A["API<br>FastAPI"]
    A <--> B[("SQLite")]
    A <--> P["Página web"]
    C["Cámara"] --> N["MoveNet<br>en el navegador"]
    N --> R["Ángulo, repeticiones<br>y puntaje"]
    R --> P
```

El video se analiza en tu navegador y no se envía a ningún sitio. Al servidor solo llega el resumen de la serie.

## Probarlo sin la pulsera

Requiere Python 3.12 o posterior e internet para descargar el modelo de la cámara.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m ezview
```

1. Abre http://127.0.0.1:8000 y crea una cuenta. Todo se guarda en tu equipo.
2. Agrega una pulsera y copia la clave que aparece.
3. En otra terminal, inicia el simulador:

```bash
EZVIEW_CLAVE="la clave" python simulador.py
```

Para la cámara, ponte de lado y pulsa **Empezar serie**.

## Armar la pulsera

<img src="docs/circuito.jpg" alt="Circuito sobre la mesa: ESP32, batería, regulador y luces encendidas" width="600">

| Pieza | Conexión al ESP32 |
| --- | --- |
| MPU6050 | SDA al 21, SCL al 22 |
| LED RGB | Rojo al 18, verde al 19, azul al 23 |
| Batería | A través de un regulador de voltaje |

1. Instala MicroPython en el ESP32.
2. Copia `pulsera/config.example.py` como `pulsera/config.py` y complétalo.
3. Copia a la placa `main.py`, `reglas.py`, `mpu6050.py` y `config.py`.
4. Inicia el servidor con `python -m ezview --red` para que la pulsera pueda conectarse.

El eje que detecta el giro de la muñeca depende de cómo quede colocado el sensor. Se ajusta en `EJE_TORSION`, dentro de `pulsera/reglas.py`.

<img src="docs/brazalete-arriba.jpg" alt="Las dos cajas del brazalete vistas desde arriba" width="300">

## Seguridad

- Las contraseñas se guardan protegidas con scrypt. De las sesiones y las claves de las pulseras solo se guarda un resumen.
- Tras cinco intentos fallidos, hay que esperar cinco minutos.
- La opción `--red` usa HTTP y está pensada para una red de confianza. Para publicarlo en internet hace falta HTTPS, y también para usar la cámara desde otro equipo.

## Pruebas

```bash
pip install -r requirements-pruebas.txt
python -m pytest
node --test tests/curl.test.mjs
```

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `pulsera/` | Programa del ESP32 y reglas de la luz |
| `ezview/` | API y base de datos |
| `ezview/web/` | Página, cámara y conteo de repeticiones |
| `simulador.py` | Imita a la pulsera |

## Contacto

César Vera · [LinkedIn](https://www.linkedin.com/in/cesar-mateo-vera) · cesar.vera.andrade@gmail.com
