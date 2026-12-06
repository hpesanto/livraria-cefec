import { useEffect, useState } from 'react'
import { EMPRESA, telefoneLink, whatsappLink } from '../empresa.js'
import Saude from './Saude.jsx'

// Rodapé fixo de todas as telas.
// Esquerda: indicadores de saúde da aplicação (health check).
// Direita: assinatura da empresa responsável; ao clicar, abre os dados de contato.
export default function Rodape() {
  const [aberto, setAberto] = useState(false)

  useEffect(() => {
    if (!aberto) return
    const esc = (e) => e.key === 'Escape' && setAberto(false)
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [aberto])

  return (
    <footer className="rodape">
      <Saude />

      <button type="button" className="assinatura" onClick={() => setAberto(true)}
              title={`Desenvolvido por ${EMPRESA.razaoSocial}`} aria-haspopup="dialog">
        <small>desenvolvido por</small>
        <span className="assinatura-marca">{EMPRESA.marca}</span>
      </button>

      {aberto && (
        <div className="modal" onClick={() => setAberto(false)}>
          <div className="modal-corpo cartao-empresa" role="dialog" aria-modal="true" aria-labelledby="titulo-empresa"
               onClick={(e) => e.stopPropagation()}>
            <button type="button" className="fechar" onClick={() => setAberto(false)} aria-label="Fechar">×</button>
            <p id="titulo-empresa" className="assinatura-marca grande">{EMPRESA.marca}</p>
            <p className="razao-social">{EMPRESA.razaoSocial}</p>
            <dl className="dados-empresa">
              <dt>Responsável</dt>
              <dd>{EMPRESA.responsavel}</dd>
              <dt>Contato</dt>
              <dd>
                <a href={telefoneLink}>{EMPRESA.telefone}</a>
                <a className="whatsapp" href={whatsappLink} target="_blank" rel="noopener noreferrer">WhatsApp</a>
              </dd>
              <dt>E-mail</dt>
              <dd><a href={`mailto:${EMPRESA.email}`}>{EMPRESA.email}</a></dd>
            </dl>
            <button type="button" className="primario grande" autoFocus onClick={() => setAberto(false)}>Fechar</button>
          </div>
        </div>
      )}
    </footer>
  )
}
