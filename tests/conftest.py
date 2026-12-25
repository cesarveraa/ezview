import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RAIZ = Path(__file__).parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "pulsera")]

from ezview.api import crear_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return crear_app(tmp_path / "prueba.db")


@pytest.fixture
def cliente(app):
    """Devuelve una función que crea un navegador nuevo, con cuenta si se le da un nombre."""

    def nuevo(nombre=None):
        c = TestClient(app)
        if nombre:
            r = c.post("/api/registro", json={"nombre": nombre, "correo": f"{nombre}@ejemplo.com", "clave": "una clave larga"})
            assert r.status_code == 201
        return c

    return nuevo
