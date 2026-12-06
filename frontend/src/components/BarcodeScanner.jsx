import { useEffect, useRef, useState } from 'react'

/**
 * Lê código de barras pela câmera (celular/webcam).
 * Atenção: navegadores só liberam a câmera em HTTPS ou em http://localhost.
 * No balcão, um leitor USB de código de barras é mais rápido: ele "digita" o código
 * no campo que estiver com foco, sem precisar deste componente.
 */
export default function BarcodeScanner({ onLeitura, onFechar }) {
  const ref = useRef(null)
  const [erro, setErro] = useState(null)

  useEffect(() => {
    const id = 'leitor-' + Math.random().toString(36).slice(2)
    ref.current.id = id
    let leitor = null
    let ativo = true
    // Carrega a biblioteca da câmera só quando necessário (deixa o app mais leve)
    import('html5-qrcode').then(({ Html5Qrcode, Html5QrcodeSupportedFormats }) => {
    if (!ativo) return
    leitor = new Html5Qrcode(id, {
      formatsToSupport: [
        Html5QrcodeSupportedFormats.EAN_13,
        Html5QrcodeSupportedFormats.EAN_8,
        Html5QrcodeSupportedFormats.UPC_A,
        Html5QrcodeSupportedFormats.CODE_128,
      ],
      verbose: false,
    })
    leitor
      .start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 280, height: 140 } },
        (texto) => {
          if (!ativo) return
          ativo = false
          leitor.stop().catch(() => {}).finally(() => onLeitura(texto))
        },
      )
      .catch((e) =>
        setErro(
          window.isSecureContext
            ? `Não foi possível abrir a câmera: ${e}`
            : 'A câmera só funciona em HTTPS (ou localhost). Veja o README para habilitar HTTPS na rede.',
        ),
      )
    })
    return () => {
      ativo = false
      if (leitor?.isScanning) leitor.stop().catch(() => {})
    }
  }, [])

  return (
    <div className="modal" onClick={onFechar}>
      <div className="modal-corpo" onClick={(e) => e.stopPropagation()}>
        <h3>Aponte para o código de barras</h3>
        <div ref={ref} className="leitor" />
        {erro && <p className="erro">{erro}</p>}
        <button onClick={onFechar}>Fechar</button>
      </div>
    </div>
  )
}
