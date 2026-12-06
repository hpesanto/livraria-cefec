import { useEffect, useState } from 'react'
import { api, capaDe, moeda } from '../api.js'
import BarcodeScanner from '../components/BarcodeScanner.jsx'

export default function Catalogo({ ir }) {
  const [q, setQ] = useState('')
  const [livros, setLivros] = useState([])
  const [comEstoque, setComEstoque] = useState(false)
  const [scanner, setScanner] = useState(false)
  const [erro, setErro] = useState(null)

  const pesquisar = (termo = q) =>
    api.livros({ q: termo, somente_com_estoque: comEstoque || undefined }).then(setLivros).catch((e) => setErro(e.message))

  useEffect(() => {
    const t = setTimeout(pesquisar, 250)
    return () => clearTimeout(t)
  }, [q, comEstoque])

  return (
    <section>
      <div className="barra">
        <input autoFocus placeholder="Pesquisar por título, autor, espírito, editora ou ISBN…" value={q}
               onChange={(e) => setQ(e.target.value)} />
        <button onClick={() => setScanner(true)} title="Ler código de barras">📷</button>
        <button className="primario" onClick={() => ir('livro')}>+ Novo livro</button>
      </div>
      <label className="check"><input type="checkbox" checked={comEstoque} onChange={(e) => setComEstoque(e.target.checked)} /> Somente com estoque</label>
      {erro && <p className="erro">{erro}</p>}

      <div className="lista-livros">
        {livros.map((l) => (
          <article key={l.id} className="cartao-livro" onClick={() => ir('livro', { livroId: l.id })}>
            {capaDe(l) ? <img src={capaDe(l)} alt="" /> : <div className="sem-capa">📖</div>}
            <div>
              <h3>{l.titulo}</h3>
              <p className="sub">
                {l.autor}{l.espirito && <> · pelo espírito <b>{l.espirito}</b></>}
              </p>
              <p className="sub">{[l.editora, l.categoria, l.isbn].filter(Boolean).join(' · ')}</p>
              <div className="etiquetas">
                {l.itens_estoque.map((i) => (
                  <span key={i.id} className={`etiqueta ${i.quantidade <= i.estoque_minimo ? 'alerta' : ''}`}>
                    {i.condicao === 'NOVO' ? 'Novo' : 'Usado'}: {i.quantidade} un · {moeda(i.preco_venda)}
                  </span>
                ))}
                {l.itens_estoque.length === 0 && <span className="etiqueta alerta">sem estoque cadastrado</span>}
              </div>
            </div>
          </article>
        ))}
        {livros.length === 0 && <p className="vazio">Nenhum livro encontrado.</p>}
      </div>

      {scanner && (
        <BarcodeScanner onFechar={() => setScanner(false)} onLeitura={(c) => { setScanner(false); setQ(c) }} />
      )}
    </section>
  )
}
