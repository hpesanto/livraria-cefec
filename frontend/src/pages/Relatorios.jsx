import { useEffect, useState } from 'react'
import { api, hoje, moeda } from '../api.js'

const inicioDoMes = () => hoje().slice(0, 8) + '01'

export default function Relatorios() {
  const [periodo, setPeriodo] = useState({ inicio: inicioDoMes(), fim: hoje() })
  const [vendas, setVendas] = useState(null)
  const [estoque, setEstoque] = useState(null)
  const [erro, setErro] = useState(null)

  useEffect(() => { api.relVendas(periodo).then(setVendas).catch((e) => setErro(e.message)) }, [periodo])
  useEffect(() => { api.relEstoque().then(setEstoque).catch((e) => setErro(e.message)) }, [])

  const r = vendas?.resumo
  const maxDia = Math.max(1, ...(vendas?.por_dia || []).map((d) => d.total))

  return (
    <section className="relatorios">
      <h2>Vendas</h2>
      <div className="barra">
        <label>De <input type="date" value={periodo.inicio} onChange={(e) => setPeriodo({ ...periodo, inicio: e.target.value })} /></label>
        <label>Até <input type="date" value={periodo.fim} onChange={(e) => setPeriodo({ ...periodo, fim: e.target.value })} /></label>
        <a className="botao" href={api.csvVendas(periodo)}>⬇ Exportar CSV</a>
      </div>
      {erro && <p className="erro">{erro}</p>}
      {r && (
        <>
          <div className="cards">
            <div><small>Faturamento</small><b>{moeda(r.faturamento)}</b></div>
            <div><small>Margem bruta</small><b>{moeda(r.margem_bruta)}</b><small>{r.margem_percentual}%</small></div>
            <div><small>Vendas</small><b>{r.quantidade_vendas}</b><small>ticket médio {moeda(r.ticket_medio)}</small></div>
            <div><small>Livros vendidos</small><b>{r.livros_vendidos}</b></div>
            <div><small>Custo da mercadoria</small><b>{moeda(r.custo_mercadoria)}</b>{r.livros_sem_custo > 0 && <small>{r.livros_sem_custo} sem custo (usados)</small>}</div>
            <div><small>Descontos</small><b>{moeda(r.descontos)}</b></div>
          </div>

          <div className="colunas">
            <div>
              <h4>Por forma de pagamento</h4>
              <table className="tabela"><tbody>{vendas.por_forma_pagamento.map((p) => <tr key={p.forma}><td>{p.forma.toLowerCase()}</td><td>{moeda(p.total)}</td></tr>)}</tbody></table>
              <h4>Novos × usados</h4>
              <table className="tabela"><tbody>{vendas.por_condicao.map((p) => <tr key={p.condicao}><td>{p.condicao.toLowerCase()}</td><td>{p.livros} un</td><td>{moeda(p.total)}</td></tr>)}</tbody></table>
              <h4>Por dia</h4>
              <div className="barras">
                {vendas.por_dia.map((d) => (
                  <div key={d.dia} title={`${d.vendas} vendas`}>
                    <span>{d.dia.split('-').reverse().slice(0, 2).join('/')}</span>
                    <i style={{ width: `${(d.total / maxDia) * 100}%` }} />
                    <span>{moeda(d.total)}</span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h4>Mais vendidos</h4>
              <table className="tabela">
                <tbody>{vendas.mais_vendidos.map((m, n) => <tr key={m.livro_id}><td>{n + 1}.</td><td>{m.titulo}<small>{m.autor}</small></td><td>{m.quantidade}</td><td>{moeda(m.total)}</td></tr>)}</tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <h2>Estoque</h2>
      {estoque && (
        <>
          <div className="barra"><a className="botao" href={api.csvEstoque()}>⬇ Exportar CSV</a></div>
          <div className="cards">
            <div><small>Títulos</small><b>{estoque.totais.titulos}</b></div>
            <div><small>Exemplares</small><b>{estoque.totais.exemplares}</b></div>
            <div><small>Valor a custo</small><b>{moeda(estoque.totais.valor_custo)}</b></div>
            <div><small>Valor a preço de venda</small><b>{moeda(estoque.totais.valor_venda)}</b></div>
            <div><small>Abaixo do mínimo</small><b>{estoque.totais.itens_abaixo_minimo}</b></div>
            <div><small>Zerados</small><b>{estoque.totais.itens_zerados}</b></div>
          </div>
        </>
      )}
    </section>
  )
}
