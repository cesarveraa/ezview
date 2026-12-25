import sqlite3

import pytest

from ezview import api

LECTURA = {"t": 1000, "aceleracion": [0, 0, 1], "giro": [40, -90, 2], "color": "verde", "motivo": "bien"}
SERIE = {"brazo": "derecho", "repeticiones": 8, "puntaje": 90, "angulo_min": 45, "angulo_max": 160}


def enviar(c, clave, *lecturas):
    return c.post("/api/lecturas", json={"lecturas": list(lecturas) or [LECTURA]}, headers={"X-Clave-Pulsera": clave})


@pytest.mark.parametrize(
    "metodo, ruta",
    [
        ("GET", "yo"),
        ("GET", "pulseras"),
        ("POST", "pulseras"),
        ("DELETE", "pulseras/1"),
        ("GET", "pulseras/1/lecturas"),
        ("GET", "series"),
        ("POST", "series"),
        ("POST", "lecturas"),
    ],
)
def test_sin_sesion_no_se_ve_nada(cliente, metodo, ruta):
    cuerpo = {"pulseras": {"nombre": "x"}, "series": SERIE, "lecturas": {"lecturas": [LECTURA]}}.get(ruta)
    c = cliente()
    assert c.request(metodo, f"/api/{ruta}", json=cuerpo if metodo == "POST" else None).status_code == 401
    c.cookies.set("sesion", "inventada")
    assert c.request(metodo, f"/api/{ruta}", json=cuerpo if metodo == "POST" else None).status_code == 401


def test_todas_las_rutas_estan_revisadas(app):
    """Si se agrega una ruta, hay que decidir quién puede usarla y sumarla a la prueba anterior."""
    rutas = {(m, r.path) for r in app.routes if hasattr(r, "methods") for m in r.methods}
    assert len(rutas) == 11


def test_entrar_y_salir(cliente):
    cliente("ana")
    c = cliente()
    r = c.post("/api/entrar", json={"correo": " ANA@ejemplo.com ", "clave": "una clave larga"})
    assert r.status_code == 200
    assert "HttpOnly" in r.headers["set-cookie"] and "SameSite=strict" in r.headers["set-cookie"]
    assert c.get("/api/yo").json() == {"nombre": "ana"}
    token = c.cookies["sesion"]
    c.post("/api/salir")
    c.cookies.set("sesion", token)
    assert c.get("/api/yo").status_code == 401


def test_la_sesion_vence(cliente, monkeypatch):
    c = cliente("ana")
    ahora = api.time.time()
    monkeypatch.setattr(api.time, "time", lambda: ahora + api.DURACION_SESION + 1)
    assert c.get("/api/yo").status_code == 401


def test_no_dice_si_el_correo_existe_al_entrar(cliente):
    cliente("ana")
    c = cliente()
    mala = c.post("/api/entrar", json={"correo": "ana@ejemplo.com", "clave": "otra"})
    nadie = c.post("/api/entrar", json={"correo": "nadie@ejemplo.com", "clave": "otra"})
    assert mala.status_code == nadie.status_code == 401
    assert mala.json() == nadie.json()


def test_frena_los_intentos_repetidos(cliente):
    cliente("ana")
    c = cliente()
    for _ in range(5):
        assert c.post("/api/entrar", json={"correo": "ana@ejemplo.com", "clave": "mala"}).status_code == 401
    assert c.post("/api/entrar", json={"correo": "ana@ejemplo.com", "clave": "una clave larga"}).status_code == 429


@pytest.mark.parametrize(
    "cambio", [{"clave": "corta"}, {"correo": "sin-arroba"}, {"nombre": "  "}, {"admin": True}]
)
def test_registro_invalido(cliente, cambio):
    datos = {"nombre": "Ana", "correo": "ana@ejemplo.com", "clave": "una clave larga"} | cambio
    assert cliente().post("/api/registro", json=datos).status_code == 422


def test_correo_repetido(cliente):
    cliente("ana")
    datos = {"nombre": "Otra", "correo": "ANA@ejemplo.com", "clave": "una clave larga"}
    assert cliente().post("/api/registro", json=datos).status_code == 409


def test_la_base_no_guarda_secretos(cliente, tmp_path):
    c = cliente("ana")
    clave = c.post("/api/pulseras", json={"nombre": "derecha"}).json()["clave"]
    with sqlite3.connect(tmp_path / "prueba.db") as base:
        contenido = "\n".join(base.iterdump())
    assert "ana@ejemplo.com" in contenido
    for secreto in ("una clave larga", clave, c.cookies["sesion"]):
        assert secreto not in contenido


def test_lecturas_de_la_pulsera(cliente):
    c = cliente("ana")
    p = c.post("/api/pulseras", json={"nombre": "derecha"}).json()
    assert "clave" not in c.get("/api/pulseras").json()[0]
    r = enviar(cliente(), p["clave"], LECTURA, LECTURA | {"t": 1500, "color": "rojo", "motivo": "muneca"})
    assert r.json() == {"recibidas": 2}
    vistas = c.get(f"/api/pulseras/{p['id']}/lecturas").json()
    assert [v["color"] for v in vistas] == ["verde", "rojo"]
    assert vistas[0]["giro"] == 90
    assert vistas[0]["hace"] - vistas[1]["hace"] == pytest.approx(0.5, abs=0.02)
    assert c.get(f"/api/pulseras/{p['id']}/lecturas?desde={vistas[1]['id']}").json() == []


def test_cada_persona_ve_solo_lo_suyo(cliente):
    ana, beto = cliente("ana"), cliente("beto")
    p = ana.post("/api/pulseras", json={"nombre": "derecha"}).json()
    ana.post("/api/series", json=SERIE)
    assert beto.get("/api/pulseras").json() == beto.get("/api/series").json() == []
    assert beto.get(f"/api/pulseras/{p['id']}/lecturas").status_code == 404
    assert beto.delete(f"/api/pulseras/{p['id']}").status_code == 404
    assert enviar(beto, p["clave"]).status_code == 200


def test_al_quitar_la_pulsera_su_clave_deja_de_servir(cliente):
    c = cliente("ana")
    p = c.post("/api/pulseras", json={"nombre": "derecha"}).json()
    enviar(c, p["clave"])
    assert c.delete(f"/api/pulseras/{p['id']}").status_code == 204
    assert enviar(c, p["clave"]).status_code == 401


def test_limite_de_pulseras(cliente):
    c = cliente("ana")
    codigos = [c.post("/api/pulseras", json={"nombre": "x"}).status_code for _ in range(api.MAX_PULSERAS + 1)]
    assert codigos == [201] * api.MAX_PULSERAS + [409]


def test_guarda_solo_las_ultimas_lecturas(cliente, monkeypatch):
    monkeypatch.setattr(api, "LECTURAS_GUARDADAS", 5)
    c = cliente("ana")
    p = c.post("/api/pulseras", json={"nombre": "derecha"}).json()
    enviar(c, p["clave"], *[LECTURA | {"t": i * 100, "giro": [i, 0, 0]} for i in range(12)])
    assert [v["giro"] for v in c.get(f"/api/pulseras/{p['id']}/lecturas").json()] == [7, 8, 9, 10, 11]


@pytest.mark.parametrize("cambio", [{"color": "<b>"}, {"giro": [1, 2]}, {"giro": [1, 2, 99999]}, {"t": -1}])
def test_lectura_invalida(cliente, cambio):
    c = cliente("ana")
    p = c.post("/api/pulseras", json={"nombre": "derecha"}).json()
    assert enviar(c, p["clave"], LECTURA | cambio).status_code == 422


def test_series(cliente):
    c = cliente("ana")
    assert c.post("/api/series", json=SERIE).status_code == 201
    assert c.post("/api/series", json=SERIE | {"puntaje": 101}).status_code == 422
    guardada = c.get("/api/series").json()[0]
    assert {k: guardada[k] for k in SERIE} == SERIE


def test_la_pagina_abre(cliente):
    r = cliente().get("/")
    assert r.status_code == 200 and "EzView" in r.text
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
