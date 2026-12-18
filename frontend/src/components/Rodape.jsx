import { useState } from 'react'
import { EMPRESA, telefoneLink, whatsappLink } from '../empresa.js'
import Modal from './Modal.jsx'
import Saude from './Saude.jsx'

// Rodapé fixo de todas as telas.
// Esquerda: indicadores de saúde da aplicação (health check).
// Direita: assinatura da empresa responsável; ao clicar, abre os dados de contato.
export default function Rodape() {
  const [aberto, setAberto] = useState(false)

  return (
    <footer className="rodape">
      <Saude />

      <p className="rodape-cefec" title="Centro Espírita Fé, Esperança e Caridade">
        Livraria do <span className="cefec-longo">Centro Espírita Fé, Esperança e Caridade (CEFEC)</span>
        <span className="cefec-curto">CEFEC</span>
      </p>

      <button type="button" className="assinatura" onClick={() => setAberto(true)}
              title={`Desenvolvido por ${EMPRESA.razaoSocial}`} aria-haspopup="dialog">
        <small>desenvolvido por</small>
        <span className="assinatura-marca">{EMPRESA.marca}</span>
      </button>

      {aberto && (
        <Modal onFechar={() => setAberto(false)} className="cartao-empresa" aria-labelledby="titulo-empresa">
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
        </Modal>
      )}
    </footer>
  )
}
