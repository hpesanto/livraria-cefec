import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { PERFIS, inicial, quando, useSessao } from '../sessao.js'

const semAcento = (s) => s.normalize('NFD').replace(/\p{Diacritic}/gu, '')
const sugerirLogin = (nome) => semAcento(nome.trim().split(/\s+/)[0] || '').toLowerCase().replace(/[^a-z0-9._-]/g, '')

function gerarSenha() {
  // fácil de ditar: sem letras/números parecidos (l, 1, O, 0)
  const letras = 'abcdefghjkmnpqrstuvwxyz', numeros = '23456789'
  const sortear = (s, n) => Array.from(crypto.getRandomValues(new Uint32Array(n)), (x) => s[x % s.length]).join('')
  return sortear(letras, 5) + sortear(numeros, 3)
}

export default function Usuarios() {
  const { usuario: eu } = useSessao()
  const [usuarios, setUsuarios] = useState([])
  const [form, setForm] = useState(null)        // novo ou edição
  const [entrega, setEntrega] = useState(null)  // {nome, login, senha} para repassar à pessoa
  const [erro, setErro] = useState(null)

  const carregar = () => api.usuarios().then(setUsuarios).catch((e) => setErro(e.message))
  useEffect(() => { carregar() }, [])

  const novo = () => { setErro(null); setForm({ nome: '', login: '', perfil: 'OPERADOR', senha: gerarSenha(), loginManual: false }) }
  const editar = (u) => { setErro(null); setForm({ ...u, editando: true }) }

  async function salvar(e) {
    e.preventDefault(); setErro(null)
    try {
      if (form.editando) {
        await api.atualizarUsuario(form.id, { nome: form.nome, perfil: form.perfil })
      } else {
        const u = await api.criarUsuario({ nome: form.nome, login: form.login, perfil: form.perfil, senha_provisoria: form.senha })
        setEntrega({ nome: u.nome, login: u.login, senha: form.senha, novo: true })
      }
      setForm(null); carregar()
    } catch (err) { setErro(err.message) }
  }

  async function alternarAtivo(u) {
    const acao = u.ativo ? 'Desativar' : 'Reativar'
    if (!confirm(`${acao} o acesso de ${u.nome}?${u.ativo ? ' A pessoa será desconectada na hora.' : ''}`)) return
    setErro(null)
    try { await api.atualizarUsuario(u.id, { ativo: !u.ativo }); carregar() } catch (err) { setErro(err.message) }
  }

  async function redefinir(u) {
    if (!confirm(`Gerar uma nova senha provisória para ${u.nome}? A senha atual deixa de funcionar.`)) return
    setErro(null)
    const senha = gerarSenha()
    try { await api.redefinirSenha(u.id, { senha_provisoria: senha }); setEntrega({ nome: u.nome, login: u.login, senha }); carregar() }
    catch (err) { setErro(err.message) }
  }

  return (
    <section>
      <div className="barra">
        <h2 style={{ flex: 1, margin: 0 }}>Usuários</h2>
        <button className="primario" onClick={novo}>+ Novo usuário</button>
      </div>
      {erro && !form && <p className="erro">{erro}</p>}

      <div className="lista-usuarios">
        {usuarios.map((u) => (
          <div key={u.id} className={`cartao-usuario ${u.ativo ? '' : 'inativo'}`}>
            <span className="avatar">{inicial(u.nome)}</span>
            <div className="info-livro">
              <b>{u.nome}{u.id === eu.id && <em className="voce"> (você)</em>}</b>
              <small>login: {u.login}</small>
              <div className="etiquetas">
                <span className={`etiqueta ${u.perfil === 'ADMIN' ? 'admin' : ''}`}>{PERFIS[u.perfil].rotulo}</span>
                {!u.ativo && <span className="etiqueta alerta">Desativado</span>}
                {u.ativo && u.deve_trocar_senha && <span className="etiqueta alerta">Aguardando 1º acesso</span>}
              </div>
              <small>{u.ultimo_acesso ? `Último acesso ${quando(u.ultimo_acesso)}` : 'Nunca entrou'}</small>
            </div>
            <div className="acoes-linha vertical">
              <button onClick={() => editar(u)}>Editar</button>
              <button onClick={() => redefinir(u)}>Nova senha</button>
              {u.id !== eu.id && <button className={u.ativo ? 'perigo' : ''} onClick={() => alternarAtivo(u)}>{u.ativo ? 'Desativar' : 'Reativar'}</button>}
            </div>
          </div>
        ))}
      </div>

      {form && (
        <div className="modal" onClick={() => setForm(null)}>
          <form className="modal-corpo estreito formulario" onClick={(e) => e.stopPropagation()} onSubmit={salvar}>
            <h3>{form.editando ? `Editar ${form.nome}` : 'Novo usuário'}</h3>
            <label>Nome
              <input autoFocus value={form.nome} onChange={(e) => {
                const nome = e.target.value
                setForm((f) => ({ ...f, nome, login: f.editando || f.loginManual ? f.login : sugerirLogin(nome) }))
              }} placeholder="ex.: Maria Aparecida" />
            </label>
            {!form.editando && (
              <label>Login (usado para entrar)
                <input value={form.login} autoCapitalize="none" spellCheck={false}
                       onChange={(e) => setForm((f) => ({ ...f, login: e.target.value.toLowerCase(), loginManual: true }))} />
              </label>
            )}
            <fieldset className="perfis">
              <legend>Perfil</legend>
              {Object.entries(PERFIS).map(([k, p]) => (
                <label key={k} className={`opcao-perfil ${form.perfil === k ? 'marcado' : ''}`}>
                  <input type="radio" name="perfil" checked={form.perfil === k} onChange={() => setForm((f) => ({ ...f, perfil: k }))} />
                  <span><b>{p.rotulo}</b><small>{p.descricao}</small></span>
                </label>
              ))}
            </fieldset>
            {!form.editando && (
              <label>Senha provisória
                <span className="campo-senha">
                  <input value={form.senha} onChange={(e) => setForm((f) => ({ ...f, senha: e.target.value }))} />
                  <button type="button" className="link" onClick={() => setForm((f) => ({ ...f, senha: gerarSenha() }))}>Gerar outra</button>
                </span>
                <small>A pessoa troca por uma senha própria no primeiro acesso.</small>
              </label>
            )}
            {erro && <p className="erro">{erro}</p>}
            <div className="acoes">
              <button type="button" onClick={() => setForm(null)}>Cancelar</button>
              <button className="primario" type="submit">{form.editando ? 'Salvar' : 'Criar usuário'}</button>
            </div>
          </form>
        </div>
      )}

      {entrega && (
        <div className="modal" onClick={() => setEntrega(null)}>
          <div className="modal-corpo estreito" onClick={(e) => e.stopPropagation()}>
            <h3>{entrega.novo ? `✅ ${entrega.nome} foi cadastrado(a)` : `🔑 Nova senha de ${entrega.nome}`}</h3>
            <p>Entregue estes dados à pessoa (anote ou mostre a tela):</p>
            <div className="entrega-senha">
              <p>Usuário <b>{entrega.login}</b></p>
              <p>Senha provisória <b>{entrega.senha}</b></p>
            </div>
            <p className="dica">No primeiro acesso o sistema pede para criar uma senha pessoal. Esta senha não será mostrada de novo.</p>
            <button className="primario grande" onClick={() => setEntrega(null)}>Pronto</button>
          </div>
        </div>
      )}
    </section>
  )
}
