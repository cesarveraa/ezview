// Carga MoveNet solo cuando se enciende la cámara. El video no sale del navegador.

const LIBRERIAS = [
  ['https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js', 'sha384-vE8hbVJ4lezako5rlvE7bY0BVzWlFhZncPlckrqNwcUQpVtgbENTgZ8TBbnPjZre'],
  ['https://cdn.jsdelivr.net/npm/@tensorflow-models/pose-detection@2.1.3/dist/pose-detection.min.js', 'sha384-pjg3ZYfXdbqsHl42YTyNHeHMzvrwQUvEuQ7tTn6+tDmoUkSD3ItK1sBa73y1l0H3'],
]

// Sin esta variable, TensorFlow.js la crea evaluando texto, y la política de seguridad de la página lo bloquea.
globalThis.regeneratorRuntime ??= undefined

let detector = null

function cargar([src, integrity]) {
  return new Promise((listo, error) => {
    const s = Object.assign(document.createElement('script'), { src, integrity, crossOrigin: 'anonymous', onload: listo })
    s.onerror = () => {
      s.remove()
      error(new Error('No se pudo descargar el modelo. Revisa tu conexión a internet.'))
    }
    document.head.append(s)
  })
}

export function prepararDetector() {
  detector ??= (async () => {
    for (const l of LIBRERIAS) await cargar(l)
    await tf.ready()
    const d = await poseDetection.createDetector(poseDetection.SupportedModels.MoveNet, {
      modelType: poseDetection.movenet.modelType.SINGLEPOSE_LIGHTNING,
    })
    return async video => (await d.estimatePoses(video))[0]?.keypoints ?? []
  })().catch(e => {
    detector = null
    throw e
  })
  return detector
}
