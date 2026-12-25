import { ContadorCurl } from './curl.js'
import { prepararDetector } from './postura.js'

const $ = id => document.getElementById(id)
const ESTADOS = { bien: 'Buen movimiento', rapido: 'Más despacio', lento: 'Muy lento', muneca: 'No gires la muñeca', reposo: 'En reposo' }
const SEGUNDOS_GRAFICO = 20

class ErrorApi extends Error {
  constructor(mensaje, codigo) { super(mensaje); this.codigo = codigo }
}

async function api(ruta, metodo = 'GET', cuerpo) {
  let r
  try {
    r = await fetch('/api/' + ruta, {
      method: metodo,
      headers: cuerpo ? { 'Content-Type': 'application/json' } : {},
      body: cuerpo && JSON.stringify(cuerpo),
    })
  } catch {
    throw new ErrorApi('No hay conexión con el servidor.', 0)
  }
  const datos = r.status === 204 ? null : await r.json().catch(() => null)
  if (r.ok) return datos
  if (r.status === 401 && ruta !== 'entrar') mostrarAcceso()
  throw new ErrorApi(typeof datos?.detail === 'string' ? datos.detail : 'Revisa los datos e inténtalo de nuevo.', r.status)
}

let ocultarAviso
function avisar(mensaje) {
  $('aviso').textContent = mensaje
  $('aviso').hidden = false
  clearTimeout(ocultarAviso)
  ocultarAviso = setTimeout(() => { $('aviso').hidden = true }, 6000)
}

const intentar = accion => async evento => {
  evento?.preventDefault()
  try { await accion(evento) } catch (e) { if (e.codigo !== 401) avisar(e.message) }
}

// ---------- Acceso ----------
let creando = false

function modoAcceso(crear) {
  creando = crear
  const f = $('acceso-form')
  $('acceso-titulo').textContent = $('acceso-boton').textContent = crear ? 'Crear cuenta' : 'Entrar'
  $('cambiar-modo').textContent = crear ? 'Ya tengo una cuenta' : 'Crear una cuenta'
  $('campo-nombre').hidden = $('ayuda-clave').hidden = !crear
  f.nombre.required = crear
  f.clave.minLength = crear ? 10 : 0
  f.clave.autocomplete = crear ? 'new-password' : 'current-password'
  $('acceso-error').textContent = ''
}

function mostrarAcceso() {
  detenerCamara()
  clearTimeout(siguienteConsulta)
  pulseraActiva = null
  $('panel').hidden = $('saludo').hidden = $('clave-caja').hidden = true
  $('clave-nueva').textContent = ''
  $('acceso').hidden = false
}

async function mostrarPanel(nombre) {
  $('nombre').textContent = nombre
  $('acceso').hidden = true
  $('panel').hidden = $('saludo').hidden = false
  $('acceso-form').reset()
  limpiarMedidas()
  await Promise.all([cargarPulseras(), cargarSeries()])
}

$('cambiar-modo').onclick = () => modoAcceso(!creando)
$('acceso-form').onsubmit = async e => {
  e.preventDefault()
  const f = e.target
  $('acceso-boton').disabled = true
  $('acceso-error').textContent = ''
  try {
    const datos = { correo: f.correo.value, clave: f.clave.value }
    const { nombre } = await (creando ? api('registro', 'POST', { ...datos, nombre: f.nombre.value }) : api('entrar', 'POST', datos))
    await mostrarPanel(nombre)
  } catch (error) {
    $('acceso-error').textContent = error.message
  } finally {
    $('acceso-boton').disabled = false
  }
}
$('salir').onclick = intentar(async () => { await api('salir', 'POST'); modoAcceso(false); mostrarAcceso() })

// ---------- Pulsera ----------
let pulseraActiva = null
let lecturas = []
let siguienteConsulta

async function cargarPulseras(elegir) {
  const lista = await api('pulseras')
  if (elegir || !lista.some(p => p.id === pulseraActiva)) pulseraActiva = elegir ?? lista[0]?.id ?? null
  $('pulseras').replaceChildren(...lista.map(p => {
    const li = document.createElement('li')
    const etiqueta = document.createElement('label')
    const opcion = Object.assign(document.createElement('input'), { type: 'radio', name: 'pulsera', checked: p.id === pulseraActiva })
    opcion.onchange = () => { pulseraActiva = p.id; reiniciarLecturas() }
    etiqueta.append(opcion, p.nombre)
    const quitar = Object.assign(document.createElement('button'), { className: 'enlace', textContent: 'Quitar' })
    quitar.setAttribute('aria-label', `Quitar ${p.nombre}`)
    quitar.onclick = intentar(async () => {
      if (!confirm(`¿Quitar "${p.nombre}"? También se borran sus lecturas.`)) return
      await api('pulseras/' + p.id, 'DELETE')
      $('clave-caja').hidden = true
      await cargarPulseras()
    })
    li.append(etiqueta, quitar)
    return li
  }))
  reiniciarLecturas()
}

function reiniciarLecturas() {
  lecturas = []
  clearTimeout(siguienteConsulta)
  pintarPulsera()
  if (pulseraActiva) consultar(pulseraActiva)
}

async function consultar(id) {
  try {
    const nuevas = await api(`pulseras/${id}/lecturas?desde=${lecturas.at(-1)?.id ?? 0}`)
    if (id !== pulseraActiva) return
    const ahora = performance.now() / 1000
    lecturas.push(...nuevas.map(l => ({ ...l, momento: ahora - l.hace })))
    lecturas = lecturas.filter(l => ahora - l.momento < SEGUNDOS_GRAFICO)
    pintarPulsera()
  } catch (e) {
    if (e.codigo === 401 || id !== pulseraActiva) return
    $('semaforo').dataset.color = 'apagado'
    $('estado').textContent = e.message
  }
  siguienteConsulta = setTimeout(consultar, 500, id)
}

function pintarPulsera() {
  const ahora = performance.now() / 1000
  const ultima = lecturas.at(-1)
  const activa = ultima && ahora - ultima.momento < 4
  $('semaforo').dataset.color = activa ? ultima.color : 'apagado'
  const texto = activa ? ESTADOS[ultima.motivo] : pulseraActiva ? 'Esperando a la pulsera' : 'Sin pulsera'
  if ($('estado').textContent !== texto) $('estado').textContent = texto
  $('grafico-caja').hidden = !lecturas.length
  $('linea').setAttribute('points', lecturas.map(l => {
    const x = 400 * (1 - (ahora - l.momento) / SEGUNDOS_GRAFICO)
    return `${x.toFixed(1)},${(149 - Math.min(l.giro, 250) * 89 / 150).toFixed(1)}`
  }).join(' '))
}

$('nueva-pulsera').onsubmit = intentar(async e => {
  const f = e.target
  const nueva = await api('pulseras', 'POST', { nombre: f.nombre.value })
  f.reset()
  $('clave-nueva').textContent = nueva.clave
  $('clave-caja').hidden = false
  await cargarPulseras(nueva.id)
})

// ---------- Cámara ----------
let flujo = null
let turno = 0 // cambia al detener, para descartar lo que quedó en marcha
let contador = null

function limpiarMedidas() {
  $('repeticiones').textContent = '0'
  $('angulo').textContent = $('puntaje').textContent = '–'
  $('consejo').textContent = ''
}

function detenerCamara() {
  turno++
  flujo?.getTracks().forEach(t => t.stop())
  flujo = null
  $('video').srcObject = null
  $('esqueleto').getContext('2d').clearRect(0, 0, $('esqueleto').width, $('esqueleto').height)
  $('visor-texto').hidden = false
  $('empezar').textContent = 'Empezar serie'
  $('empezar').disabled = false
  window.speechSynthesis?.cancel()
}

async function empezar() {
  const mio = ++turno
  $('empezar').disabled = true
  $('empezar').textContent = 'Preparando…'
  limpiarMedidas()
  try {
    if (!navigator.mediaDevices) throw new Error('La cámara solo funciona en localhost o con HTTPS.')
    const nuevo = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } }).catch(() => {
      throw new Error('No se pudo abrir la cámara. Revisa el permiso del navegador.')
    })
    if (mio !== turno) return nuevo.getTracks().forEach(t => t.stop())
    flujo = nuevo
    $('video').srcObject = nuevo
    await $('video').play()
    const detectar = await prepararDetector()
    if (mio !== turno) return
    contador = new ContadorCurl()
    $('visor-texto').hidden = true
    $('empezar').textContent = 'Terminar serie'
    $('empezar').disabled = false
    await analizar(detectar, mio)
  } catch (e) {
    if (mio !== turno) return
    detenerCamara()
    throw e
  }
}

async function analizar(detectar, mio) {
  while (mio === turno) {
    const puntos = await detectar($('video'))
    if (mio !== turno) return
    const rep = contador.agregar(puntos, performance.now())
    dibujar(puntos)
    $('angulo').textContent = contador.angulo === null ? '–' : Math.round(contador.angulo) + '°'
    if (rep) {
      $('repeticiones').textContent = contador.repeticiones.length
      $('puntaje').textContent = rep.puntaje
      $('consejo').textContent = rep.consejo
      hablar(`${contador.repeticiones.length}. ${rep.consejo}`)
    }
    await new Promise(requestAnimationFrame)
  }
}

function dibujar(puntos) {
  const lienzo = $('esqueleto')
  const video = $('video')
  if (lienzo.width !== video.videoWidth) Object.assign(lienzo, { width: video.videoWidth, height: video.videoHeight })
  const g = lienzo.getContext('2d')
  g.clearRect(0, 0, lienzo.width, lienzo.height)
  g.strokeStyle = g.fillStyle = '#5be38f'
  g.lineWidth = 5
  for (const lado of ['left', 'right']) {
    const partes = ['wrist', 'elbow', 'shoulder', 'hip'].map(n => puntos.find(p => p.name === `${lado}_${n}`))
    partes.forEach((p, i) => {
      if (!p || p.score < 0.35) return
      g.beginPath(); g.arc(p.x, p.y, 7, 0, 7); g.fill()
      const q = partes[i + 1]
      if (q?.score >= 0.35) { g.beginPath(); g.moveTo(p.x, p.y); g.lineTo(q.x, q.y); g.stroke() }
    })
  }
}

function hablar(texto) {
  if (!$('voz').checked || !window.speechSynthesis) return
  speechSynthesis.cancel()
  speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(texto), { lang: 'es' }))
}

$('empezar').onclick = intentar(async () => {
  if (!flujo) return empezar()
  const resumen = contador?.resumen()
  detenerCamara()
  if (!resumen) { $('consejo').textContent = 'No se contó ninguna repetición, así que no se guardó la serie.'; return }
  await api('series', 'POST', resumen)
  $('consejo').textContent = `Serie guardada: ${resumen.repeticiones} repeticiones, puntaje ${resumen.puntaje}.`
  await cargarSeries()
})

// ---------- Historial ----------
async function cargarSeries() {
  const series = await api('series')
  $('sin-series').hidden = series.length > 0
  $('series').hidden = !series.length
  const fecha = new Intl.DateTimeFormat('es', { dateStyle: 'medium', timeStyle: 'short' })
  $('series').tBodies[0].replaceChildren(...series.map(s => {
    const fila = document.createElement('tr')
    const celdas = [fecha.format(s.momento * 1000), s.brazo, s.repeticiones, `${s.angulo_min}° a ${s.angulo_max}°`, s.puntaje]
    fila.append(...celdas.map(v => Object.assign(document.createElement('td'), { textContent: v })))
    return fila
  }))
}

api('yo').then(u => mostrarPanel(u.nombre)).catch(e => { if (e.codigo !== 401) { mostrarAcceso(); avisar(e.message) } })
