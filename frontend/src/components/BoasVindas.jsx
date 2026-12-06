import { useEffect } from 'react'
import { inicial, primeiroNome, quando, saudacao } from '../sessao.js'

// Cartão de boas-vindas mostrado logo depois de entrar. Some sozinho em alguns segundos.
export default function BoasVindas({ usuario, ultimoAcesso, onFechar }) {
  const { texto, emoji } = saudacao()
  useEffect(() => {
    const t = setTimeout(onFechar, 7000)
    const esc = (e) => e.key === 'Escape' && onFechar()
    window.addEventListener('keydown', esc)
    return () => { clearTimeout(t); window.removeEventListener('keydown', esc) }
  }, [onFechar])

  return (
    <div className="boas-vindas" onClick={onFechar} role="dialog" aria-label="Boas-vindas">
      <div className="boas-vindas-cartao" onClick={(e) => e.stopPropagation()}>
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
