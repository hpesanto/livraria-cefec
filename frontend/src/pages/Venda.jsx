import { useEffect, useRef, useState } from 'react'
import { api, capaDe, moeda } from '../api.js'
import BarcodeScanner from '../components/BarcodeScanner.jsx'
import { ehAdmin, primeiroNome, useSessao } from '../sessao.js'

const FORMAS = [['DINHEIRO', '💵 Dinheiro'], ['PIX', '⚡ Pix'], ['DEBITO', '💳 Débito'], ['CREDITO', '💳 Crédito'], ['OUTRO', 'Outro']]

export default function Venda() {
  const { usuario } = useSessao()
  const admin = ehAdmin(usuario)
  const [q, setQ] = useState('')
  const [resultados, setResultados] = useState([])
  const [carrinho, setCarrinho] = useState([]) // {item, livro, quantidade}
  const [desconto, setDesconto] = useState('')
  const [forma, setForma] = useState('PIX')
  const [vendasHoje, setVendasHoje] = useState([])
  const [msg, setMsg] = useState(null)
  const [erro, setErro] = useState(null)
  const [scanner, setScanner] = useState(false)
  const campo = useRef(null)

  const carregarVendas = () => api.vendas().then(setVendasHoje).catch(() => {})
  useEffect(() => { carregarVendas() }, [])

  useEffect(() => {
    if (q.length < 2) { setResultados([]); return }
    const t = setTimeout(() => api.livros({ q, somente_com_estoque: true, limite: 10 }).then(setResultados), 250)
    return () => clearTimeout(t)
  }, [q])

  function adicionar(livro, item) {
    setErro(null); setMsg(null)
    setCarrinho((c) => {
      const ex = c.find((x) => x.item.id === item.id)
      const qtd = (ex?.quantidade || 0) + 1
      if (qtd > item.quantidade) { setErro(`Só há ${item.quantidade} exemplar(es) de "${livro.titulo}" (${item.condicao.toLowerCase()}).`); return c }
      return ex ? c.map((x) => (x.item.id === item.id ? { ...x, quantidade: qtd } : x)) : [...c, { livro, item, quantidade: 1 }]
    })
    setQ(''); setResultados([]); campo.current?.focus()
  }

  // Leitor de código de barras: digita o código + Enter
  async function aoEnter(codigo = q) {
    if (!codigo) return
    const livros = await api.livros({ q: codigo, somente_com_estoque: true, limite: 10 })
    const disponiveis = livros.flatMap((l) => l.itens_estoque.filter((i) => i.quantidade > 0).map((i) => [l, i]))
    if (disponiveis.length === 1) adicionar(...disponiveis[0])
    else if (disponiveis.length === 0) { setErro(`Nenhum livro com estoque para "${codigo}".`); setQ('') }
    else { setQ(codigo); setResultados(livros) }
  }

  const alterarQtd = (id, delta) => setCarrinho((c) => c.flatMap((x) => {
    if (x.item.id !== id) return [x]
    const qtd = x.quantidade + delta
    if (qtd <= 0) return []
    if (qtd > x.item.quantidade) return [x]
    return [{ ...x, quantidade: qtd }]
  }))

  const subtotal = carrinho.reduce((s, x) => s + Number(x.item.preco_venda) * x.quantidade, 0)
  const total = Math.max(subtotal - (Number(desconto) || 0), 0)

  async function finalizar() {
    setErro(null)
    try {
      const v = await api.vender({
        forma_pagamento: forma, desconto: Number(desconto) || 0,
        itens: carrinho.map((x) => ({ item_estoque_id: x.item.id, quantidade: x.quantidade })),
      })
      setMsg(`Venda nº ${v.id} registrada: ${moeda(v.total)} (${forma.toLowerCase()}). Estoque atualizado.`)
      setCarrinho([]); setDesconto(''); carregarVendas(); campo.current?.focus()
    } catch (e) { setErro(e.message) }
  }

  async function cancelar(v) {
    if (!confirm(`Cancelar a venda nº ${v.id} (${moeda(v.total)})? Os livros voltam ao estoque.`)) return
    try { await api.cancelarVenda(v.id); carregarVendas() } catch (e) { setErro(e.message) }
  }

  const totalHoje = vendasHoje.filter((v) => v.status === 'CONCLUIDA').reduce((s, v) => s + Number(v.total), 0)

  return (
    <section className="pdv">
      <div className="pdv-esq">
        <div className="barra">
          <input ref={campo} autoFocus placeholder="Passe o código de barras ou pesquise o livro…" value={q}
                 onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && aoEnter()} />
          <button onClick={() => setScanner(true)} title="Ler com a câmera">📷</button>
        </div>
        {resultados.length > 0 && (
          <ul className="resultados">
            {resultados.map((l) => (
              <li key={l.id}>
                {capaDe(l) ? <img src={capaDe(l)} alt="" /> : <span className="sem-capa mini">📖</span>}
                <div className="info-livro"><b>{l.titulo}</b><small>{l.autor}{l.espirito && ` · ${l.espirito}`}</small></div>
                {l.itens_estoque.filter((i) => i.quantidade > 0).map((i) => (
                  <button key={i.id} onClick={() => adicionar(l, i)}>
                    {i.condicao === 'NOVO' ? 'Novo' : 'Usado'} {moeda(i.preco_venda)} <small>({i.quantidade})</small>
                  </button>
                ))}
              </li>
            ))}
          </ul>
        )}

        {/* No celular o painel da direita fica no fim da página: avisos também aqui em cima */}
        {(msg || erro) && <div className="avisos-celular">{msg && <p className="info">{msg}</p>}{erro && <p className="erro">{erro}</p>}</div>}
        <table className="carrinho responsiva">
          <thead><tr><th>Livro</th><th>Cond.</th><th>Qtd</th><th>Preço</th><th>Total</th></tr></thead>
          <tbody>
            {carrinho.map((x) => (
              <tr key={x.item.id}>
                <td className="titulo-linha">{x.livro.titulo}</td>
                <td data-rotulo="Condição">{x.item.condicao === 'NOVO' ? 'Novo' : 'Usado'}</td>
                <td data-rotulo="Quantidade" className="qtd">
                  <button onClick={() => alterarQtd(x.item.id, -1)} aria-label="Diminuir quantidade">−</button>{x.quantidade}
                  <button onClick={() => alterarQtd(x.item.id, 1)} aria-label="Aumentar quantidade">+</button>
                </td>
                <td data-rotulo="Preço">{moeda(x.item.preco_venda)}</td>
                <td data-rotulo="Total"><b>{moeda(x.item.preco_venda * x.quantidade)}</b></td>
              </tr>
            ))}
            {carrinho.length === 0 && <tr><td colSpan={5} className="vazio">Carrinho vazio</td></tr>}
          </tbody>
        </table>
      </div>

      <aside className="pdv-dir">
        <p>Subtotal <span>{moeda(subtotal)}</span></p>
        <label>Desconto (R$)<input type="number" step="0.01" min="0" value={desconto} onChange={(e) => setDesconto(e.target.value)} /></label>
        <p className="total">Total <span>{moeda(total)}</span></p>
        <div className="formas">
          {FORMAS.map(([k, r]) => <button key={k} className={forma === k ? 'ativo' : ''} onClick={() => setForma(k)}>{r}</button>)}
        </div>
        <button className="primario grande" disabled={!carrinho.length} onClick={finalizar}>Finalizar venda</button>
        {msg && <p className="info">{msg}</p>}
        {erro && <p className="erro">{erro}</p>}

        <h4>{admin ? 'Vendas de hoje' : 'Suas vendas de hoje'} · {moeda(totalHoje)}</h4>
        <ul className="vendas-hoje">
          {vendasHoje.map((v) => (
            <li key={v.id} className={v.status === 'CANCELADA' ? 'cancelada' : ''}>
              <span>#{v.id} {new Date(v.data).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })} · {v.itens.reduce((s, i) => s + i.quantidade, 0)} livro(s) · {moeda(v.total)} · {v.forma_pagamento.toLowerCase()}{admin && v.vendedor && ` · ${primeiroNome(v.vendedor)}`}</span>
              {v.status === 'CANCELADA' ? <em>cancelada</em> : v.pode_cancelar && <button onClick={() => cancelar(v)}>cancelar</button>}
            </li>
          ))}
          {vendasHoje.length === 0 && <li className="vazio">Nenhuma venda ainda hoje.</li>}
        </ul>
      </aside>

      {/* Celular: total, forma de pagamento e Finalizar sempre à vista no rodapé da tela */}
      {carrinho.length > 0 && (
        <div className="pdv-barra">
          <div className="pdv-barra-total">
            <small>{carrinho.reduce((s, x) => s + x.quantidade, 0)} livro(s)</small>
            <b>{moeda(total)}</b>
          </div>
          <select value={forma} onChange={(e) => setForma(e.target.value)} aria-label="Forma de pagamento">
            {FORMAS.map(([k, r]) => <option key={k} value={k}>{r}</option>)}
          </select>
          <button className="primario" onClick={finalizar}>Finalizar</button>
        </div>
      )}

      {scanner && <BarcodeScanner onFechar={() => setScanner(false)} onLeitura={(c) => { setScanner(false); aoEnter(c) }} />}
    </section>
  )
}
