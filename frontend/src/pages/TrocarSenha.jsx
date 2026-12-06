import { useState } from 'react'
import { api } from '../api.js'
import { primeiroNome } from '../sessao.js'

// obrigatoria = primeiro acesso ou senha redefinida pelo administrador (tela cheia).
// Caso contrário, é aberta pelo menu do usuário (janela).
export default function TrocarSenha({ usuario, obrigatoria, primeiroAcesso, onConcluir, onCancelar }) {
  const [atual, setAtual] = useState('')
  const [nova, setNova] = useState('')
  const [confirma, setConfirma] = useState('')
  const [ver, setVer] = useState(false)
  const [erro, setErro] = useState(null)
  const [enviando, setEnviando] = useState(false)

  const regras = [
    [nova.length >= 8, 'Pelo menos 8 caracteres'],
    [/[a-zA-Z]/.test(nova) && /\d/.test(nova), 'Letras e números'],
    [nova.length > 0 && nova === confirma, 'As duas senhas conferem'],
  ]
  const ok = regras.every(([v]) => v) && atual

  async function salvar(e) {
    e.preventDefault()
    if (!ok) { setErro('Confira os itens abaixo da nova senha.'); return }
    setEnviando(true); setErro(null)
    try {
      const s = await api.trocarSenha({ senha_atual: atual, nova_senha: nova })
      onConcluir(s.usuario)
    } catch (err) { setErro(err.message) } finally { setEnviando(false) }
  }

  const formulario = (
    <form className="login-cartao" onSubmit={salvar} noValidate>
      {obrigatoria ? (
        <>
          <p className="login-saudacao">🔐 Só mais um passo</p>
          <h1>Olá, {primeiroNome(usuario.nome)}! Crie sua senha pessoal</h1>
          <p className="sub">
            {primeiroAcesso ? 'Este é o seu primeiro acesso.' : 'Sua senha foi redefinida pelo administrador.'}{' '}
            Troque a senha provisória por uma que só você saiba.
          </p>
        </>
      ) : (
        <h2>Trocar minha senha</h2>
      )}
      <label>{obrigatoria ? 'Senha provisória (a que você recebeu)' : 'Senha atual'}
        <input type={ver ? 'text' : 'password'} autoComplete="current-password" autoFocus value={atual}
               onChange={(e) => setAtual(e.target.value)} />
      </label>
      <label>Nova senha
        <input type={ver ? 'text' : 'password'} autoComplete="new-password" value={nova} onChange={(e) => setNova(e.target.value)} />
      </label>
      <label>Repita a nova senha
        <input type={ver ? 'text' : 'password'} autoComplete="new-password" value={confirma} onChange={(e) => setConfirma(e.target.value)} />
      </label>
      <label className="check"><input type="checkbox" checked={ver} onChange={(e) => setVer(e.target.checked)} /> Mostrar senhas</label>
      <ul className="regras-senha">
        {regras.map(([v, txt]) => <li key={txt} className={v ? 'ok' : ''}>{v ? '✓' : '○'} {txt}</li>)}
      </ul>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <button className="primario grande" type="submit" disabled={enviando}>{enviando ? 'Salvando…' : 'Salvar nova senha'}</button>
      {obrigatoria
        ? <button type="button" className="link centro" onClick={onCancelar}>Sair e entrar com outro usuário</button>
        : <button type="button" onClick={onCancelar}>Cancelar</button>}
    </form>
  )

  if (obrigatoria) return <div className="login-pagina so-cartao">{formulario}</div>
  return (
    <div className="modal" onClick={onCancelar}>
      <div className="modal-corpo estreito" onClick={(e) => e.stopPropagation()}>{formulario}</div>
    </div>
  )
}
