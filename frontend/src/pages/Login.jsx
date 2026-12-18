import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api.js'
import { MAXIMAS, esquecer, inicial, lembrar, lerLembrado, saudacao } from '../sessao.js'
import logo from '../assets/logo-livraria.png'
import logoBranco from '../assets/logo-livraria-branco.png'

export default function Login({ onEntrar, aviso }) {
  const lembrado = useMemo(lerLembrado, [])
  const [conhecido, setConhecido] = useState(!!lembrado)
  const [login, setLogin] = useState(lembrado?.login || '')
  const [senha, setSenha] = useState('')
  const [verSenha, setVerSenha] = useState(false)
  const [capsLock, setCapsLock] = useState(false)
  const [erro, setErro] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const campoSenha = useRef(null)
  const campoLogin = useRef(null)
  const [maxima, setMaxima] = useState(null)
  const { texto, emoji } = saudacao()

  // Mensagem sorteada entre as cadastradas pelo administrador (reserva local se falhar)
  useEffect(() => {
    const reserva = () => MAXIMAS[Math.floor(Math.random() * MAXIMAS.length)]
    api.mensagemAleatoria().then((m) => setMaxima(m || reserva())).catch(() => setMaxima(reserva()))
  }, [])

  function outraPessoa() {
    esquecer()
    setConhecido(false); setLogin(''); setSenha(''); setErro(null)
    setTimeout(() => campoLogin.current?.focus(), 0)
  }

  async function entrar(e) {
    e.preventDefault()
    if (!login.trim() || !senha) { setErro('Informe seu usuário e sua senha.'); return }
    setEnviando(true); setErro(null)
    try {
      const sessao = await api.login({ login: login.trim(), senha })
      lembrar(sessao.usuario)
      onEntrar(sessao)
    } catch (err) {
      setErro(err.message)
      setSenha('')
      campoSenha.current?.focus()
    } finally {
      setEnviando(false)
    }
  }

  const verificarCaps = (e) => setCapsLock(!!e.getModifierState?.('CapsLock'))

  return (
    <div className="login-pagina">
      <section className="login-acolhida" aria-hidden="true">
        <div className="login-marca">
          <img className="login-logo" src={logoBranco} alt="" />
          <div><strong>Livraria Leopoldo Machado</strong><small>Livros que iluminam caminhos</small></div>
        </div>
        {maxima ? (
          <blockquote key={maxima.texto}>
            “{maxima.texto}”
            {maxima.autor && <cite>— {maxima.autor}</cite>}
            {maxima.fonte && <small className="fonte-mensagem">{maxima.fonte}</small>}
          </blockquote>
        ) : <blockquote aria-hidden="true" />}
        <p className="login-rodape">Cadastro, estoque e vendas da livraria espírita do
          <br />Centro Espírita Fé, Esperança e Caridade (CEFEC)</p>
      </section>

      <form className="login-cartao" onSubmit={entrar} noValidate>
        <div className="login-marca so-celular">
          <img className="login-logo" src={logo} alt="" />
          <div><strong>Livraria Leopoldo Machado</strong><small>Centro Espírita Fé, Esperança e Caridade</small></div>
        </div>
        <p className="login-saudacao">{emoji} {texto}!</p>
        <h1>{conhecido ? `Que bom te ver de novo, ${lembrado.nome}!` : 'Que alegria ter você aqui'}</h1>
        <p className="sub">{conhecido ? 'Digite sua senha para começar o turno.' : 'Entre com seu usuário e senha para começar.'}</p>

        {aviso && <p className="info" role="status">{aviso}</p>}

        {conhecido ? (
          <div className="login-conhecido">
            <span className="avatar">{inicial(lembrado.nome)}</span>
            <div><b>{lembrado.nome}</b><small>{login}</small></div>
            <button type="button" className="link" onClick={outraPessoa}>Não é você?</button>
            <input type="text" name="username" autoComplete="username" value={login} readOnly hidden />
          </div>
        ) : (
          <label>Usuário
            <input ref={campoLogin} name="username" autoComplete="username" autoCapitalize="none" spellCheck={false}
                   autoFocus value={login} onChange={(e) => setLogin(e.target.value)} placeholder="ex.: maria" />
          </label>
        )}

        <label>Senha
          <span className="campo-senha">
            <input ref={campoSenha} name="password" type={verSenha ? 'text' : 'password'} autoComplete="current-password"
                   autoFocus={conhecido} value={senha} onChange={(e) => setSenha(e.target.value)}
                   onKeyUp={verificarCaps} onKeyDown={verificarCaps} placeholder="Sua senha" />
            <button type="button" className="link" onClick={() => setVerSenha((v) => !v)}
                    aria-label={verSenha ? 'Ocultar senha' : 'Mostrar senha'}>{verSenha ? 'Ocultar' : 'Mostrar'}</button>
          </span>
        </label>
        {capsLock && <p className="dica alerta-caps">⇪ O Caps Lock está ligado.</p>}

        {erro && <p className="erro" role="alert">{erro}</p>}

        <button className="primario grande" type="submit" disabled={enviando}>
          {enviando ? 'Entrando…' : 'Entrar'}
        </button>
        <p className="dica centro">Esqueceu a senha? Peça ao administrador para redefini-la.</p>
      </form>
    </div>
  )
}
