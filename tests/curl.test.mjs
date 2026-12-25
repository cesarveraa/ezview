import assert from 'node:assert/strict'
import test from 'node:test'
import { ContadorCurl, angulo, elegirBrazo, evaluar } from '../ezview/web/curl.js'

/** Puntos de una persona de perfil con el codo en ese ángulo. */
function persona(grados, { lado = 'right', score = 0.9, separacion = 5 } = {}) {
  const rad = g => g * Math.PI / 180
  const hombro = { x: 300, y: 100 }
  const codo = { x: 300 + 100 * Math.sin(rad(separacion)), y: 100 + 100 * Math.cos(rad(separacion)) }
  const direccion = Math.atan2(hombro.y - codo.y, hombro.x - codo.x) + rad(grados)
  const muneca = { x: codo.x + 90 * Math.cos(direccion), y: codo.y + 90 * Math.sin(direccion) }
  return Object.entries({ shoulder: hombro, elbow: codo, wrist: muneca, hip: { x: 300, y: 300 } })
    .map(([n, p]) => ({ ...p, name: `${lado}_${n}`, score }))
}

function hacer(contador, repeticiones, { segundos = 3, min = 40, max = 165, inicio = 0, ...opciones } = {}) {
  const salidas = []
  const total = repeticiones * segundos * 30
  for (let i = 0; i <= total + 15; i++) {
    const fase = Math.min(i, total) / (segundos * 30) * 2 * Math.PI
    const grados = min + (max - min) * (1 + Math.cos(fase)) / 2
    const r = contador.agregar(persona(grados, opciones), inicio + i * 1000 / 30)
    if (r) salidas.push(r)
  }
  return salidas
}

test('mide el ángulo del codo', () => {
  assert.equal(Math.round(angulo({ x: 0, y: 1 }, { x: 0, y: 0 }, { x: 1, y: 0 })), 90)
  for (const g of [30, 90, 175]) {
    const b = elegirBrazo(persona(g))
    assert.equal(Math.round(angulo(b.hombro, b.codo, b.muneca)), g)
  }
})

test('cuenta cada repetición una vez', () => {
  const c = new ContadorCurl()
  const r = hacer(c, 5)
  assert.equal(r.length, 5)
  assert.ok(r.every(x => x.puntaje >= 95 && x.consejo === 'Buena repetición'), JSON.stringify(r))
  assert.equal(c.resumen().repeticiones, 5)
  assert.equal(c.resumen().brazo, 'derecho')
})

test('no cuenta medias repeticiones ni temblores', () => {
  assert.equal(hacer(new ContadorCurl(), 4, { min: 90 }).length, 0)
  assert.equal(hacer(new ContadorCurl(), 20, { min: 135, max: 155, segundos: 1 }).length, 0)
})

test('no cuenta si empieza con el brazo flexionado', () => {
  const c = new ContadorCurl()
  assert.equal(c.agregar(persona(40), 0), null)
  for (let i = 1; i < 20; i++) assert.equal(c.agregar(persona(165), i * 33), null)
})

test('da el consejo que corresponde', () => {
  const consejo = o => hacer(new ContadorCurl(), 3, o).at(-1).consejo
  assert.equal(consejo({ segundos: 1 }), 'Hazlo más lento')
  assert.equal(consejo({ separacion: 50 }), 'Mantén el codo pegado al cuerpo')
  assert.equal(consejo({ min: 60 }), 'Sube un poco más')
  assert.equal(consejo({ max: 149 }), 'Estira más el brazo al bajar')
})

test('el puntaje queda entre 0 y 100', () => {
  assert.equal(evaluar({ min: 40, max: 170, segundos: 3, codo: 10 }).puntaje, 100)
  assert.equal(evaluar({ min: 100, max: 100, segundos: 0, codo: 90 }).puntaje, 0)
})

test('ignora a quien no se ve bien', () => {
  const c = new ContadorCurl()
  assert.equal(hacer(c, 3, { score: 0.1 }).length, 0)
  assert.equal(c.agregar([], 0), null)
  assert.equal(c.resumen(), null)
})

test('descarta la repetición si pierde de vista el brazo', () => {
  const c = new ContadorCurl()
  for (let i = 0; i < 10; i++) c.agregar(persona(165), i * 33)
  for (let i = 10; i < 30; i++) c.agregar(persona(40), i * 33)
  for (let i = 0; i < 20; i++) assert.equal(c.agregar(persona(165), 5000 + i * 33), null)
})
