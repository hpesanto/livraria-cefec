import { useEffect, useRef, useState } from 'react'
import Modal from './Modal.jsx'
import { capturarVideo } from '../imagem.js'

/**
 * Tira a foto da capa pela câmera (celular ou webcam), com visualização ao vivo —
 * como o leitor de código de barras. A foto sai já reduzida (ver imagem.js).
 * Navegadores só liberam a câmera em HTTPS ou em http://localhost.
 */
export default function CameraFoto({ onFoto, onFechar }) {
  const video = useRef(null)
  const [erro, setErro] = useState(null)
  const [pronta, setPronta] = useState(false)
  const [foto, setFoto] = useState(null) // { arquivo, url } aguardando confirmação

  useEffect(() => {
    let fluxo = null
    let ativo = true
    if (!navigator.mediaDevices?.getUserMedia) {
      setErro(window.isSecureContext
        ? 'Este navegador não permite usar a câmera. Use “Escolher arquivo”.'
        : 'A câmera só funciona em HTTPS (ou localhost). Use “Escolher arquivo”.')
      return
    }
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1920 } }, audio: false })
      .then((s) => {
        if (!ativo) { s.getTracks().forEach((t) => t.stop()); return }
        fluxo = s
        video.current.srcObject = s
        video.current.play().catch(() => {})
      })
      .catch((e) =>
        setErro(e?.name === 'NotAllowedError'
          ? 'A câmera foi bloqueada. Libere o acesso à câmera nas configurações do navegador para este site, ou use “Escolher arquivo”.'
          : `Não foi possível abrir a câmera (${e?.message || e}). Use “Escolher arquivo”.`),
      )
    return () => {
      ativo = false
      fluxo?.getTracks().forEach((t) => t.stop())
    }
  }, [])

  useEffect(() => () => foto && URL.revokeObjectURL(foto.url), [foto])

  async function tirar() {
    try {
      const arquivo = await capturarVideo(video.current)
      setFoto({ arquivo, url: URL.createObjectURL(arquivo) })
    } catch (e) { setErro(e.message) }
  }

  return (
    <Modal onFechar={onFechar}>
      <h3>Foto do livro</h3>
      <div className="camera">
        <video ref={video} playsInline muted onLoadedData={() => setPronta(true)} hidden={!!foto} />
        {foto && <img src={foto.url} alt="Foto tirada" />}
      </div>
      {erro && <p className="erro">{erro}</p>}
      {!erro && !foto && <p className="dica">Enquadre a capa inteira, com boa luz e sem reflexo.</p>}
      <div className="acoes">
        {foto ? (
          <>
            <button type="button" className="primario" onClick={() => onFoto(foto.arquivo)}>Usar esta foto</button>
            <button type="button" onClick={() => setFoto(null)}>Tirar outra</button>
          </>
        ) : (
          <button type="button" className="primario" onClick={tirar} disabled={!pronta || !!erro}>📸 Tirar foto</button>
        )}
        <button type="button" onClick={onFechar}>Cancelar</button>
      </div>
    </Modal>
  )
}
