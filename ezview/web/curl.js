// Cuenta y evalúa repeticiones de curl de bíceps a partir de puntos del cuerpo.
// No usa la cámara ni el modelo, por eso se puede probar por separado.

const ABAJO = 145 // brazo estirado
const ARRIBA = 65 // brazo flexionado
const RANGO_ESTIRADO = 155
const RANGO_FLEXIONADO = 50
const SEGUNDOS_MIN = 1.5
const CODO_MAX = 25 // grados que el brazo puede separarse del torso
const CONFIANZA = 0.35
const SUAVIZADO = 0.5
const PERDIDO_MS = 1000

/** Ángulo en grados que forman a-b-c, con vértice en b. */
export function angulo(a, b, c) {
  const grados = Math.abs(Math.atan2(c.y - b.y, c.x - b.x) - Math.atan2(a.y - b.y, a.x - b.x)) * 180 / Math.PI
  return grados > 180 ? 360 - grados : grados
}

/** Elige el brazo que mejor se ve. Devuelve null si no se ve completo. */
export function elegirBrazo(puntos) {
  const lados = [['izquierdo', 'left'], ['derecho', 'right']].map(([brazo, lado]) => {
    const p = parte => puntos.find(x => x.name === `${lado}_${parte}`)
    const partes = { hombro: p('shoulder'), codo: p('elbow'), muneca: p('wrist'), cadera: p('hip') }
    const confianza = Math.min(...['hombro', 'codo', 'muneca'].map(k => partes[k]?.score ?? 0))
    return { brazo, ...partes, confianza }
  })
  const mejor = lados[0].confianza >= lados[1].confianza ? lados[0] : lados[1]
  return mejor.confianza >= CONFIANZA ? mejor : null
}

/** Puntaje de 0 a 100: recorrido 40, ritmo 30 y codo quieto 30. */
export function evaluar({ min, max, segundos, codo }) {
  const parte = (falta, margen) => Math.max(0, 1 - Math.max(0, falta) / margen)
  const estira = parte(RANGO_ESTIRADO - max, 30)
  const flexiona = parte(min - RANGO_FLEXIONADO, 30)
  const ritmo = parte(SEGUNDOS_MIN - segundos, 1)
  const quieto = codo === null ? 1 : parte(codo - CODO_MAX, 25)
  const opciones = [
    [20 * (1 - estira), 'Estira más el brazo al bajar'],
    [20 * (1 - flexiona), 'Sube un poco más'],
    [30 * (1 - ritmo), 'Hazlo más lento'],
    [30 * (1 - quieto), 'Mantén el codo pegado al cuerpo'],
  ].sort((a, b) => b[0] - a[0])
  return {
    puntaje: Math.round(20 * estira + 20 * flexiona + 30 * ritmo + 30 * quieto),
    consejo: opciones[0][0] > 3 ? opciones[0][1] : 'Buena repetición',
  }
}

export class ContadorCurl {
  constructor() {
    this.brazo = null
    this.repeticiones = []
    this.angulo = null
    this.visto = null
    this.reiniciarCiclo()
  }

  reiniciarCiclo() {
    this.fase = null // null hasta ver el brazo estirado
    this.inicio = null
    this.min = 180
    this.max = 0
    this.codo = null
  }

  /** Recibe los puntos y la hora en milisegundos. Devuelve la repetición si acaba de terminar una. */
  agregar(puntos, ahora) {
    const b = elegirBrazo(this.brazo ? puntos.filter(p => p.name.startsWith(this.brazo === 'izquierdo' ? 'left' : 'right')) : puntos)
    if (!b) return null
    if (this.visto !== null && ahora - this.visto > PERDIDO_MS) {
      this.reiniciarCiclo()
      this.angulo = null
    }
    this.visto = ahora

    const medido = angulo(b.hombro, b.codo, b.muneca)
    this.angulo = this.angulo === null ? medido : this.angulo + SUAVIZADO * (medido - this.angulo)
    const a = this.angulo

    if (this.fase === null) {
      if (a >= ABAJO) {
        this.fase = 'abajo'
        this.brazo = b.brazo
        this.max = a
        this.inicio = ahora
      }
      return null
    }

    if (this.fase === 'abajo') {
      // La repetición empieza cuando el brazo deja de estar estirado.
      if (a >= ABAJO) {
        this.inicio = ahora
        this.max = Math.max(this.max, a)
        return null
      }
      this.medirCodo(b)
      this.min = Math.min(this.min, a)
      if (a <= ARRIBA) this.fase = 'arriba'
      return null
    }

    this.medirCodo(b)
    this.min = Math.min(this.min, a)
    if (a < ABAJO) return null

    const datos = { min: this.min, max: this.max, segundos: (ahora - this.inicio) / 1000, codo: this.codo }
    const repeticion = { ...datos, ...evaluar(datos) }
    this.repeticiones.push(repeticion)
    this.reiniciarCiclo()
    this.fase = 'abajo'
    this.inicio = ahora
    this.max = a
    return repeticion
  }

  medirCodo({ cadera, hombro, codo }) {
    if (!cadera || cadera.score < CONFIANZA) return
    this.codo = Math.max(this.codo ?? 0, angulo(cadera, hombro, codo))
  }

  resumen() {
    const r = this.repeticiones
    if (!r.length) return null
    return {
      brazo: this.brazo,
      repeticiones: r.length,
      puntaje: Math.round(r.reduce((s, x) => s + x.puntaje, 0) / r.length),
      angulo_min: Math.round(Math.min(...r.map(x => x.min))),
      angulo_max: Math.round(Math.max(...r.map(x => x.max))),
    }
  }
}
