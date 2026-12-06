import Icone from './Icone.jsx'

// Janela pop-up padrão do sistema. Regra: só fecha quando o usuário pede (botão ×, Cancelar,
// Fechar...). Clique fora, Esc ou tempo NÃO fecham, para não perder o que foi digitado.
// Use sempre este componente para novos pop-ups.
//   <Modal onFechar={...} className="estreito" como="form" onSubmit={...}>...</Modal>
export default function Modal({ onFechar, className = '', como: Corpo = 'div', children, ...resto }) {
  return (
    <div className="modal" role="presentation">
      <Corpo className={`modal-corpo ${className}`} role="dialog" aria-modal="true" {...resto}>
        {onFechar && (
          <button type="button" className="fechar" onClick={onFechar} aria-label="Fechar" title="Fechar">
            <Icone nome="fechar" tamanho={20} />
          </button>
        )}
        {children}
      </Corpo>
    </div>
  )
}
