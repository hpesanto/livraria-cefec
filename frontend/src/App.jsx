import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import BoasVindas from './components/BoasVindas.jsx'
import Backup from './pages/Backup.jsx'
import Rodape from './components/Rodape.jsx'
import Catalogo from './pages/Catalogo.jsx'
import Estoque from './pages/Estoque.jsx'
import LivroForm from './pages/LivroForm.jsx'
import Login from './pages/Login.jsx'
import Mensagens from './pages/Mensagens.jsx'
import Relatorios from './pages/Relatorios.jsx'
import TrocarSenha from './pages/TrocarSenha.jsx'
import Usuarios from './pages/Usuarios.jsx'
import Venda from './pages/Venda.jsx'
import { PERFIS, SessaoContext, ehAdmin, inicial, primeiroNome } from './sessao.js'

const MENU = [
  ['venda', 'Vender'],
  ['catalogo', 'Livros'],
  ['estoque', 'Estoque'],
  ['relatorios', 'Relatórios', true],   // true = só administrador
  ['usuarios', 'Usuários', true],
  ['mensagens', 'Mensagens', true],
  ['backup', 'Backup', true],
]

export default function App() {
  const [usuario, setUsuario] = useState(undefined) // undefined = verificando; null = fora
  const [boasVindas, setBoasVindas] = useState(null) // { ultimoAcesso }
  const [aviso, setAviso] = useState(null)
  const [trocandoSenha, setTrocandoSenha] = useState(false)
  const [tela, setTela] = useState({ pagina: 'venda' })
  const ir = (pagina, extra = {}) => setTela({ pagina, ...extra })

  // Já havia sessão aberta neste navegador?
  useEffect(() => { api.eu().then(setUsuario).catch(() => setUsuario(null)) }, [])

  // Sessão expirou / foi encerrada (senha trocada, acesso desativado...)
  const usuarioRef = useRef(usuario)
  usuarioRef.current = usuario
  useEffect(() => {
    const expirou = () => {
      if (usuarioRef.current) setAviso('Sua sessão terminou. Entre novamente para continuar de onde parou.')
      setUsuario(null)
    }
    window.addEventListener('sessao-expirada', expirou)
    return () => window.removeEventListener('sessao-expirada', expirou)
  }, [])

  function aoEntrar(sessao) {
    setAviso(null)
    setTela({ pagina: 'venda' })
    setBoasVindas({ ultimoAcesso: sessao.ultimo_acesso_anterior })
    setUsuario(sessao.usuario)
  }

  async function sair() {
    try { await api.logout() } catch { /* sem conexão: sai mesmo assim */ }
    setUsuario(null); setBoasVindas(null); setTrocandoSenha(false); setAviso(null)
  }

  const fecharBoasVindas = useCallback(() => setBoasVindas(null), [])

  const comRodape = (conteudo) => <div className="app">{conteudo}<Rodape /></div>

  if (usuario === undefined) return comRodape(<div className="carregando">📚</div>)
  if (!usuario) return comRodape(<Login onEntrar={aoEntrar} aviso={aviso} />)
  if (usuario.deve_trocar_senha) {
    return comRodape(<TrocarSenha usuario={usuario} obrigatoria primeiroAcesso={!boasVindas?.ultimoAcesso}
                                  onConcluir={setUsuario} onCancelar={sair} />)
  }

  const admin = ehAdmin(usuario)
  const menu = MENU.filter(([, , soAdmin]) => admin || !soAdmin)
  const pagina = menu.some(([k]) => k === tela.pagina) || tela.pagina === 'livro' ? tela.pagina : 'venda'

  return comRodape(
    <SessaoContext.Provider value={{ usuario }}>
      <header>
        <strong>📚 Livraria CEFEC</strong>
        <nav>
          {menu.map(([k, rotulo]) => (
            <button key={k} className={pagina === k ? 'ativo' : ''} onClick={() => ir(k)}>{rotulo}</button>
          ))}
        </nav>
        <div className="usuario-topo">
          <span className="avatar pequeno">{inicial(usuario.nome)}</span>
          <span className="usuario-nome">
            {primeiroNome(usuario.nome)}
            <small>{PERFIS[usuario.perfil].rotulo}</small>
          </span>
          <button onClick={() => setTrocandoSenha(true)} title="Trocar minha senha">🔑</button>
          <button onClick={sair}>Sair</button>
        </div>
      </header>
      <main>
        {pagina === 'venda' && <Venda />}
        {pagina === 'catalogo' && <Catalogo ir={ir} />}
        {pagina === 'livro' && <LivroForm livroId={tela.livroId} isbnInicial={tela.isbn} ir={ir} />}
        {pagina === 'estoque' && <Estoque ir={ir} />}
        {pagina === 'relatorios' && admin && <Relatorios />}
        {pagina === 'usuarios' && admin && <Usuarios />}
        {pagina === 'mensagens' && admin && <Mensagens />}
        {pagina === 'backup' && admin && <Backup />}
      </main>

      {boasVindas && <BoasVindas usuario={usuario} ultimoAcesso={boasVindas.ultimoAcesso} onFechar={fecharBoasVindas} />}
      {trocandoSenha && (
        <TrocarSenha usuario={usuario} onCancelar={() => setTrocandoSenha(false)}
                     onConcluir={(u) => { setUsuario(u); setTrocandoSenha(false) }} />
      )}
    </SessaoContext.Provider>
  )
}
