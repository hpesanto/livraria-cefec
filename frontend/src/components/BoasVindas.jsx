import { inicial, primeiroNome, quando, saudacao } from '../sessao.js'

// Cartão de boas-vindas mostrado logo depois de entrar. Como todo pop-up do sistema,
// só fecha quando o usuário clica em "Começar".
export default function BoasVindas({ usuario, ultimoAcesso, onFechar }) {
  const { texto, emoji } = saudacao()

  return (
    <div className="boas-vindas" role="dialog" aria-modal="true" aria-label="Boas-vindas">
      <div className="boas-vindas-cartao">
        <span className="avatar grande">{inicial(usuario.nome)}</span>
        <p className="login-saudacao">{emoji} {texto},</p>
        <h1>{primeiroNome(usuario.nome)}!</h1>
        <p>Que bom ter você aqui. Desejamos um turno de paz, boas conversas e bons livros. 🙏</p>
        <small>
          {ultimoAcesso ? `Seu último acesso foi ${quando(ultimoAcesso)}.` : 'Este é o seu primeiro acesso. Fique à vontade!'}
        </small>
        <button className="primario grande" autoFocus onClick={onFechar}>Começar</button>
      </div>
    </div>
  )
}
