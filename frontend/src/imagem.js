// Redução de fotos no próprio navegador, antes do envio: uma foto de celular (3–8 MB)
// vira um JPEG de ~100–200 KB. O servidor reduz de novo (defesa), mas assim o envio
// é rápido mesmo no 4G e nunca esbarra no limite de tamanho do upload.

export const LADO_MAXIMO = 800 // px do lado maior — o mesmo limite do servidor
const QUALIDADE = 0.82

/** Desenha a origem (imagem ou vídeo) num canvas com o lado maior ≤ LADO_MAXIMO. */
function desenhar(origem, largura, altura) {
  const escala = Math.min(1, LADO_MAXIMO / Math.max(largura, altura))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(largura * escala)
  canvas.height = Math.round(altura * escala)
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#fff' // PNG com transparência fica com fundo branco no JPEG
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.drawImage(origem, 0, 0, canvas.width, canvas.height)
  return canvas
}

function paraArquivo(canvas) {
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(new File([blob], 'foto.jpg', { type: 'image/jpeg' })) : reject(new Error('Não foi possível gerar a foto'))),
      'image/jpeg',
      QUALIDADE,
    ),
  )
}

/** Reduz um arquivo de imagem escolhido pelo usuário. A rotação do celular (EXIF) é respeitada. */
export async function reduzirArquivo(arquivo) {
  if (!arquivo.type.startsWith('image/')) throw new Error('Escolha um arquivo de imagem (foto).')
  let img
  if ('createImageBitmap' in window) {
    try { img = await createImageBitmap(arquivo, { imageOrientation: 'from-image' }) } catch { img = null }
  }
  if (!img) {
    img = await new Promise((resolve, reject) => {
      const el = new Image()
      el.onload = () => resolve(el)
      el.onerror = () => reject(new Error('Não foi possível ler esta imagem. Tente outra foto.'))
      el.src = URL.createObjectURL(arquivo)
    })
  }
  const canvas = desenhar(img, img.width, img.height)
  img.close?.()
  return paraArquivo(canvas)
}

/** Captura o quadro atual da câmera, já reduzido. */
export function capturarVideo(video) {
  return paraArquivo(desenhar(video, video.videoWidth, video.videoHeight))
}
