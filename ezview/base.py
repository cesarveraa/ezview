"""Base de datos SQLite. Cada pedido abre y cierra su conexión."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, correo TEXT NOT NULL UNIQUE, clave TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sesiones (
    token TEXT PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE, vence REAL NOT NULL);
CREATE TABLE IF NOT EXISTS pulseras (
    id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL, clave TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS lecturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, pulsera_id INTEGER NOT NULL REFERENCES pulseras(id) ON DELETE CASCADE,
    momento REAL NOT NULL, ax REAL, ay REAL, az REAL, gx REAL, gy REAL, gz REAL, color TEXT NOT NULL, motivo TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS lecturas_pulsera ON lecturas (pulsera_id, id);
CREATE TABLE IF NOT EXISTS series (
    id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    momento REAL NOT NULL, brazo TEXT NOT NULL, repeticiones INTEGER NOT NULL, puntaje INTEGER NOT NULL,
    angulo_min INTEGER NOT NULL, angulo_max INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS series_usuario ON series (usuario_id, id);
"""


class Base:
    def __init__(self, ruta: Path):
        self.ruta = ruta
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with self.abrir() as c:
            c.execute("PRAGMA journal_mode = WAL")
            c.executescript(ESQUEMA)

    @contextmanager
    def abrir(self):
        c = sqlite3.connect(self.ruta, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        try:
            with c:
                yield c
        finally:
            c.close()
