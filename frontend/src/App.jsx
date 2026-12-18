import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import BoasVindas from './components/BoasVindas.jsx'
import Backup from './pages/Backup.jsx'
import Icone from './components/Icone.jsx'
import MenuLateral, { secoesVisiveis } from './components/MenuLateral.jsx'
import Rodape from './components/Rodape.jsx'
import logoBranco from './assets/logo-livraria-branco.png'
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

const CHAVE_RECOLHIDO = 'cefec.menuRecolhido'
const ehCelular = () => window.matchMedia('(max-width: 768px)').matches

export default function App() {
  const [usuario, setUsuario] = useState(undefined) // undefined = verificando; null = fora
  const [boasVindas, setBoasVindas] = useState(null) // { ultimoAcesso }
  const [aviso, setAviso] = useState(null)
  const [trocandoSenha, setTrocandoSenha] = useState(false)
  const [tela, setTela] = useState({ pagina: 'venda' })
  const [recolhido, setRecolhido] = useState(() => localStorage.getItem(CHAVE_RECOLHIDO) === '1')
  const [menuAberto, setMenuAberto] = useState(false) // gaveta do celular
  const ir = (pagina, extra = {}) => { setTela({ pagina, ...extra }); setMenuAberto(false) }

  // Botão ☰: no celular abre/fecha a gaveta; em telas maiores recolhe/expande (e lembra a escolha)
  function alternarMenu() {
    if (ehCelular()) { setMenuAberto((a) => !a); return }
    setRecolhido((r) => { localStorage.setItem(CHAVE_RECOLHIDO, r ? '0' : '1'); return !r })
  }

  useEffect(() => {
    if (!menuAberto) return
    const esc = (e) => e.key === 'Escape' && setMenuAberto(false)
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [menuAberto])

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
  const secoes = secoesVisiveis(admin)
  const permitidas = secoes.flatMap((s) => s.itens.map((i) => i.id))
  const pagina = permitidas.includes(tela.pagina) || tela.pagina === 'livro' ? tela.pagina : 'venda'
  const noMenu = pagina === 'livro' ? 'catalogo' : pagina // formulário do livro fica sob "Livros"

  return comRodape(
    <SessaoContext.Provider value={{ usuario }}>
      <header>
        <div className="topo-marca">
          <button className="botao-menu" onClick={alternarMenu} aria-label="Menu" aria-expanded={ehCelular() ? menuAberto : !recolhido}>
            <Icone nome={menuAberto ? 'fechar' : 'menu'} tamanho={22} />
          </button>
          <img className="topo-logo" src={logoBranco} alt="" />
          <strong className="topo-nome">Livraria <span>Leopoldo Machado</span></strong>
        </div>
        <div className="usuario-topo">
          <span className="avatar pequeno">{inicial(usuario.nome)}</span>
          <span className="usuario-nome">
            {primeiroNome(usuario.nome)}
            <small>{PERFIS[usuario.perfil].rotulo}</small>
          </span>
          <button onClick={() => setTrocandoSenha(true)} title="Trocar minha senha" aria-label="Trocar minha senha">
            <Icone nome="chave" tamanho={18} />
          </button>
          <button onClick={sair} title="Sair do sistema"><Icone nome="sair" tamanho={18} /><span className="texto-sair">Sair</span></button>
        </div>
      </header>
      <div className="corpo">
        <MenuLateral secoes={secoes} atual={noMenu} onIr={ir} recolhido={recolhido} onRecolher={alternarMenu}
                     aberto={menuAberto} onFechar={() => setMenuAberto(false)} />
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
      </div>

      {boasVindas && <BoasVindas usuario={usuario} ultimoAcesso={boasVindas.ultimoAcesso} onFechar={fecharBoasVindas} />}
      {trocandoSenha && (
        <TrocarSenha usuario={usuario} onCancelar={() => setTrocandoSenha(false)}
                     onConcluir={(u) => { setUsuario(u); setTrocandoSenha(false) }} />
      )}
    </SessaoContext.Provider>
  )
}
