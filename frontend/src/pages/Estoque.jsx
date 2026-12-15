import { useEffect, useState } from 'react'
import { api, moeda } from '../api.js'
import Modal from '../components/Modal.jsx'

const num = (s) => (s === null || s === undefined || s === '' ? null : String(s).replace(',', '.'))

export default function Estoque({ ir }) {
  const [itens, setItens] = useState([])
  const [filtro, setFiltro] = useState('')
  const [baixo, setBaixo] = useState(false)
  const [historico, setHistorico] = useState(null)
  const [erro, setErro] = useState(null)

  const carregar = () => api.estoque({ somente_abaixo_minimo: baixo || undefined }).then(setItens).catch((e) => setErro(e.message))
  useEffect(() => { carregar() }, [baixo])

  const acao = (fn) => async () => { setErro(null); try { await fn(); carregar() } catch (e) { setErro(e.message) } }

  const entrada = (i) => acao(async () => {
    const qtd = prompt(`Entrada de "${i.titulo}" (${i.condicao.toLowerCase()}) — quantidade:`, '1')
    if (!qtd) return
    const custo = i.condicao === 'NOVO' ? prompt('Custo unitário desta compra (deixe vazio se não souber):', i.custo_unitario ?? '') : ''
    await api.entrada(i.id, { quantidade: Number(qtd), custo_unitario: num(custo), observacao: i.condicao === 'USADO' ? 'Doação/recebimento' : 'Compra' })
  })
  const ajuste = (i) => acao(async () => {
    const qtd = prompt(`Inventário de "${i.titulo}": quantidade contada na prateleira`, i.quantidade)
    if (qtd === null) return
    const obs = prompt('Motivo (ex.: inventário, avaria, extravio):', 'Inventário')
    await api.ajuste(i.id, { quantidade_contada: Number(qtd), observacao: obs })
  })
  const editar = (i) => acao(async () => {
    const preco = prompt('Preço de venda:', i.preco_venda)
    if (preco === null) return
    const minimo = prompt('Estoque mínimo (alerta de reposição):', i.estoque_minimo)
    const local = prompt('Localização (estante/prateleira):', i.localizacao ?? '')
    await api.atualizarItemEstoque(i.id, { preco_venda: num(preco), estoque_minimo: Number(minimo) || 0, localizacao: local || null })
  })
  const verHistorico = async (i) => setHistorico({ item: i, movs: await api.movimentos(i.id) })

  const f = filtro.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
  const visiveis = itens.filter((i) => !f || `${i.titulo} ${i.autor} ${i.espirito} ${i.isbn}`.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase().includes(f))

  return (
    <section>
      <div className="barra">
        <input placeholder="Filtrar…" value={filtro} onChange={(e) => setFiltro(e.target.value)} />
        <label className="check"><input type="checkbox" checked={baixo} onChange={(e) => setBaixo(e.target.checked)} /> Só abaixo do mínimo</label>
      </div>
      {erro && <p className="erro">{erro}</p>}
      <table className="tabela responsiva">
        <thead><tr><th>Livro</th><th>Cond.</th><th>Qtd</th><th>Mín.</th><th>Preço</th><th>Custo médio</th><th>Local</th><th></th></tr></thead>
        <tbody>
          {visiveis.map((i) => (
            <tr key={i.id} className={i.abaixo_minimo ? 'alerta' : ''}>
              <td className="titulo-linha"><a onClick={() => ir('livro', { livroId: i.livro_id })}>{i.titulo}</a><small>{i.autor}{i.espirito && ` · ${i.espirito}`}</small></td>
              <td data-rotulo="Condição">{i.condicao === 'NOVO' ? 'Novo' : 'Usado'}</td>
              <td data-rotulo="Quantidade"><b>{i.quantidade}</b></td>
              <td data-rotulo="Mínimo">{i.estoque_minimo}</td>
              <td data-rotulo="Preço">{moeda(i.preco_venda)}</td>
              <td data-rotulo="Custo médio">{moeda(i.custo_unitario)}</td>
              <td data-rotulo="Local">{i.localizacao || '—'}</td>
              <td className="acoes-linha">
                <button onClick={entrada(i)}>+ Entrada</button>
                <button onClick={ajuste(i)}>Inventário</button>
                <button onClick={editar(i)}>Preço</button>
                <button onClick={() => verHistorico(i)}>Histórico</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {historico && (
        <Modal onFechar={() => setHistorico(null)}>
            <h3>{historico.item.titulo} ({historico.item.condicao.toLowerCase()})</h3>
            <table className="tabela responsiva">
              <thead><tr><th>Data</th><th>Tipo</th><th>Qtd</th><th>Custo</th><th>Obs.</th></tr></thead>
              <tbody>
                {historico.movs.map((m) => (
                  <tr key={m.id}>
                    <td className="titulo-linha">{new Date(m.criado_em).toLocaleString('pt-BR')}</td>
                    <td data-rotulo="Tipo">{m.tipo.replace('_', ' ').toLowerCase()}{m.venda_id && ` #${m.venda_id}`}</td>
                    <td data-rotulo="Quantidade">{m.quantidade > 0 ? `+${m.quantidade}` : m.quantidade}</td>
                    <td data-rotulo="Custo">{moeda(m.custo_unitario)}</td>
                    <td data-rotulo="Obs.">{m.observacao || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <button onClick={() => setHistorico(null)}>Fechar</button>
        </Modal>
      )}
    </section>
  )
}
