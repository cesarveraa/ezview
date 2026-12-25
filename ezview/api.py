"""API de EzView. Todo pide sesión, salvo registrarse, entrar y las lecturas, que usan la clave de su pulsera."""

import os
import sqlite3
import time
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

from .base import Base
from .seguridad import CLAVE_FICTICIA, LimiteIntentos, cifrar_clave, clave_correcta, nuevo_token, resumen

DURACION_SESION = 7 * 24 * 3600
LECTURAS_GUARDADAS = 6000  # por pulsera: unos 10 minutos
MAX_PULSERAS = 5

Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Correo = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
]
Clave = Annotated[str, StringConstraints(min_length=10, max_length=128)]
Eje = Annotated[FiniteFloat, Field(ge=-2500, le=2500)]


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registro(Modelo):
    nombre: Nombre
    correo: Correo
    clave: Clave


class Entrada(Modelo):
    correo: Correo
    clave: Annotated[str, StringConstraints(max_length=128)]


class NuevaPulsera(Modelo):
    nombre: Nombre


class Lectura(Modelo):
    t: Annotated[int, Field(ge=0)]
    aceleracion: tuple[Eje, Eje, Eje]
    giro: tuple[Eje, Eje, Eje]
    color: Literal["rojo", "amarillo", "verde", "azul"]
    motivo: Literal["bien", "rapido", "lento", "muneca", "reposo"]


class Lote(Modelo):
    lecturas: Annotated[list[Lectura], Field(min_length=1, max_length=50)]


class Serie(Modelo):
    brazo: Literal["izquierdo", "derecho"]
    repeticiones: Annotated[int, Field(ge=1, le=500)]
    puntaje: Annotated[int, Field(ge=0, le=100)]
    angulo_min: Annotated[int, Field(ge=0, le=180)]
    angulo_max: Annotated[int, Field(ge=0, le=180)]


def crear_app(ruta_base: Path | None = None) -> FastAPI:
    base = Base(ruta_base or Path(os.environ.get("EZVIEW_BASE", "datos/ezview.db")))
    limite = LimiteIntentos()
    app = FastAPI(title="EzView", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def cabeceras(pedido: Request, seguir):
        r = await seguir(pedido)
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; img-src 'self' data:; "
            "connect-src 'self' https://tfhub.dev https://www.kaggle.com https://storage.googleapis.com; "
            "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "no-referrer"
        r.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
        if pedido.url.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        else:
            r.headers["Cache-Control"] = "no-cache"
        return r

    def usuario_actual(sesion: Annotated[str | None, Cookie()] = None) -> dict:
        if sesion:
            with base.abrir() as c:
                fila = c.execute(
                    "SELECT u.id, u.nombre FROM sesiones s JOIN usuarios u ON u.id = s.usuario_id "
                    "WHERE s.token = ? AND s.vence > ?",
                    (resumen(sesion), time.time()),
                ).fetchone()
            if fila:
                return dict(fila)
        raise HTTPException(401, "Inicia sesión para continuar.")

    Usuario = Annotated[dict, Depends(usuario_actual)]

    def abrir_sesion(c: sqlite3.Connection, usuario_id: int, pedido: Request, respuesta: Response) -> None:
        token = nuevo_token()
        c.execute("DELETE FROM sesiones WHERE vence <= ?", (time.time(),))
        c.execute("INSERT INTO sesiones VALUES (?, ?, ?)", (resumen(token), usuario_id, time.time() + DURACION_SESION))
        respuesta.set_cookie(
            "sesion", token, max_age=DURACION_SESION, httponly=True, samesite="strict", secure=pedido.url.scheme == "https"
        )

    @app.post("/api/registro", status_code=201)
    def registrar(datos: Registro, pedido: Request, respuesta: Response):
        clave = cifrar_clave(datos.clave)
        try:
            with base.abrir() as c:
                nuevo = c.execute(
                    "INSERT INTO usuarios (nombre, correo, clave) VALUES (?, ?, ?)", (datos.nombre, datos.correo, clave)
                ).lastrowid
                abrir_sesion(c, nuevo, pedido, respuesta)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Ya existe una cuenta con ese correo.") from None
        return {"nombre": datos.nombre}

    @app.post("/api/entrar")
    def entrar(datos: Entrada, pedido: Request, respuesta: Response):
        quien = f"{pedido.client.host if pedido.client else ''}|{datos.correo}"
        if limite.bloqueado(quien):
            raise HTTPException(429, "Demasiados intentos. Espera cinco minutos.")
        with base.abrir() as c:
            fila = c.execute("SELECT id, nombre, clave FROM usuarios WHERE correo = ?", (datos.correo,)).fetchone()
        correcta = clave_correcta(datos.clave, fila["clave"] if fila else CLAVE_FICTICIA)
        if not fila or not correcta:
            limite.fallo(quien)
            raise HTTPException(401, "El correo o la contraseña no son correctos.")
        limite.limpiar(quien)
        with base.abrir() as c:
            abrir_sesion(c, fila["id"], pedido, respuesta)
        return {"nombre": fila["nombre"]}

    @app.post("/api/salir", status_code=204)
    def salir(respuesta: Response, sesion: Annotated[str | None, Cookie()] = None):
        if sesion:
            with base.abrir() as c:
                c.execute("DELETE FROM sesiones WHERE token = ?", (resumen(sesion),))
        respuesta.delete_cookie("sesion")

    @app.get("/api/yo")
    def yo(usuario: Usuario):
        return {"nombre": usuario["nombre"]}

    @app.get("/api/pulseras")
    def listar_pulseras(usuario: Usuario):
        with base.abrir() as c:
            filas = c.execute("SELECT id, nombre FROM pulseras WHERE usuario_id = ? ORDER BY id", (usuario["id"],))
            return [dict(f) for f in filas]

    @app.post("/api/pulseras", status_code=201)
    def agregar_pulsera(datos: NuevaPulsera, usuario: Usuario):
        clave = nuevo_token()
        with base.abrir() as c:
            c.execute("BEGIN IMMEDIATE")
            total = c.execute("SELECT COUNT(*) FROM pulseras WHERE usuario_id = ?", (usuario["id"],)).fetchone()[0]
            if total >= MAX_PULSERAS:
                raise HTTPException(409, f"Puedes tener hasta {MAX_PULSERAS} pulseras.")
            nueva = c.execute(
                "INSERT INTO pulseras (usuario_id, nombre, clave) VALUES (?, ?, ?)",
                (usuario["id"], datos.nombre, resumen(clave)),
            ).lastrowid
        # Es la única vez que se muestra: en la base solo queda su resumen.
        return {"id": nueva, "nombre": datos.nombre, "clave": clave}

    @app.delete("/api/pulseras/{pulsera_id}", status_code=204)
    def quitar_pulsera(pulsera_id: int, usuario: Usuario):
        with base.abrir() as c:
            borradas = c.execute(
                "DELETE FROM pulseras WHERE id = ? AND usuario_id = ?", (pulsera_id, usuario["id"])
            ).rowcount
        if not borradas:
            raise HTTPException(404, "No existe esa pulsera.")

    @app.post("/api/lecturas")
    def recibir_lecturas(lote: Lote, x_clave_pulsera: Annotated[str, Header(max_length=100)] = ""):
        ahora, ultimo = time.time(), lote.lecturas[-1].t
        with base.abrir() as c:
            pulsera = c.execute("SELECT id FROM pulseras WHERE clave = ?", (resumen(x_clave_pulsera),)).fetchone()
            if not pulsera:
                raise HTTPException(401, "La clave de la pulsera no es válida.")
            # La pulsera no tiene hora propia: solo cuenta milisegundos desde que se enciende.
            c.executemany(
                "INSERT INTO lecturas (pulsera_id, momento, ax, ay, az, gx, gy, gz, color, motivo) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (pulsera["id"], ahora - min(max(ultimo - x.t, 0), 60_000) / 1000, *x.aceleracion, *x.giro, x.color, x.motivo)
                    for x in lote.lecturas
                ],
            )
            c.execute(
                "DELETE FROM lecturas WHERE pulsera_id = ? AND id <= "
                "(SELECT id FROM lecturas WHERE pulsera_id = ? ORDER BY id DESC LIMIT 1 OFFSET ?)",
                (pulsera["id"], pulsera["id"], LECTURAS_GUARDADAS),
            )
        return {"recibidas": len(lote.lecturas)}

    @app.get("/api/pulseras/{pulsera_id}/lecturas")
    def ver_lecturas(pulsera_id: int, usuario: Usuario, desde: int = 0):
        """Hasta 200 lecturas posteriores a `desde`, de la más antigua a la más nueva."""
        with base.abrir() as c:
            if not c.execute(
                "SELECT 1 FROM pulseras WHERE id = ? AND usuario_id = ?", (pulsera_id, usuario["id"])
            ).fetchone():
                raise HTTPException(404, "No existe esa pulsera.")
            filas = c.execute(
                "SELECT id, momento, gx, gy, gz, color, motivo FROM lecturas "
                "WHERE pulsera_id = ? AND id > ? ORDER BY id DESC LIMIT 200",
                (pulsera_id, desde),
            ).fetchall()
        ahora = time.time()
        return [
            {
                "id": f["id"],
                "hace": round(ahora - f["momento"], 2),
                "giro": round(max(abs(f["gx"]), abs(f["gy"]), abs(f["gz"])), 1),
                "color": f["color"],
                "motivo": f["motivo"],
            }
            for f in reversed(filas)
        ]

    @app.get("/api/series")
    def listar_series(usuario: Usuario):
        with base.abrir() as c:
            filas = c.execute(
                "SELECT id, momento, brazo, repeticiones, puntaje, angulo_min, angulo_max FROM series "
                "WHERE usuario_id = ? ORDER BY id DESC LIMIT 20",
                (usuario["id"],),
            )
            return [dict(f) for f in filas]

    @app.post("/api/series", status_code=201)
    def guardar_serie(s: Serie, usuario: Usuario):
        with base.abrir() as c:
            c.execute(
                "INSERT INTO series (usuario_id, momento, brazo, repeticiones, puntaje, angulo_min, angulo_max) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (usuario["id"], time.time(), s.brazo, s.repeticiones, s.puntaje, s.angulo_min, s.angulo_max),
            )
        return {"guardada": True}

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
    return app


def __getattr__(nombre: str):
    # La base se crea al arrancar el servidor, no al importar el módulo.
    if nombre == "app":
        globals()["app"] = crear_app()
        return globals()["app"]
    raise AttributeError(nombre)
