import { useState } from 'react'
import Catalogo from './pages/Catalogo.jsx'
import LivroForm from './pages/LivroForm.jsx'
import Venda from './pages/Venda.jsx'
import Estoque from './pages/Estoque.jsx'
import Relatorios from './pages/Relatorios.jsx'

const MENU = [
  ['venda', 'Vender'],
  ['catalogo', 'Livros'],
  ['estoque', 'Estoque'],
  ['relatorios', 'Relatórios'],
]

export default function App() {
  const [tela, setTela] = useState({ pagina: 'venda' })
  const ir = (pagina, extra = {}) => setTela({ pagina, ...extra })

  return (
    <>
      <header>
        <strong>📚 Livraria CEFEC</strong>
        <nav>
          {MENU.map(([k, rotulo]) => (
            <button key={k} className={tela.pagina === k ? 'ativo' : ''} onClick={() => ir(k)}>
              {rotulo}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {tela.pagina === 'venda' && <Venda />}
        {tela.pagina === 'catalogo' && <Catalogo ir={ir} />}
        {tela.pagina === 'livro' && <LivroForm livroId={tela.livroId} isbnInicial={tela.isbn} ir={ir} />}
        {tela.pagina === 'estoque' && <Estoque ir={ir} />}
        {tela.pagina === 'relatorios' && <Relatorios />}
      </main>
    </>
  )
}
