async function req(metodo, url, corpo, isForm = false) {
  const opts = { method: metodo, headers: {} }
  if (corpo !== undefined) {
    if (isForm) opts.body = corpo
    else {
      opts.headers['Content-Type'] = 'application/json'
      opts.body = JSON.stringify(corpo)
    }
  }
  const r = await fetch(url, opts)
  if (r.status === 204) return null
  const dados = await r.json().catch(() => null)
  if (!r.ok) {
    let msg = dados?.detail ?? `Erro ${r.status}`
    if (Array.isArray(msg)) msg = msg.map((e) => `${e.loc?.slice(-1)}: ${e.msg}`).join('; ')
    throw new Error(msg)
  }
  return dados
}

const qs = (p) => {
  const s = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  return s.toString() ? `?${s}` : ''
}

export const api = {
  isbn: (codigo) => req('GET', `/api/isbn/${encodeURIComponent(codigo)}`),
  livros: (params = {}) => req('GET', `/api/livros${qs(params)}`),
  livro: (id) => req('GET', `/api/livros/${id}`),
  categorias: () => req('GET', '/api/livros/categorias'),
  criarLivro: (d) => req('POST', '/api/livros', d),
  atualizarLivro: (id, d) => req('PUT', `/api/livros/${id}`, d),
  inativarLivro: (id) => req('DELETE', `/api/livros/${id}`),
  enviarCapa: (id, arquivo) => {
    const f = new FormData()
    f.append('arquivo', arquivo)
    return req('POST', `/api/livros/${id}/capa`, f, true)
  },
  estoque: (params = {}) => req('GET', `/api/estoque${qs(params)}`),
  criarItemEstoque: (d) => req('POST', '/api/estoque', d),
  atualizarItemEstoque: (id, d) => req('PUT', `/api/estoque/${id}`, d),
  entrada: (id, d) => req('POST', `/api/estoque/${id}/entrada`, d),
  ajuste: (id, d) => req('POST', `/api/estoque/${id}/ajuste`, d),
  movimentos: (id) => req('GET', `/api/estoque/${id}/movimentos`),
  vender: (d) => req('POST', '/api/vendas', d),
  vendas: (params = {}) => req('GET', `/api/vendas${qs(params)}`),
  cancelarVenda: (id) => req('POST', `/api/vendas/${id}/cancelar`),
  relVendas: (params = {}) => req('GET', `/api/relatorios/vendas${qs(params)}`),
  relEstoque: () => req('GET', '/api/relatorios/estoque'),
  csvVendas: (params = {}) => `/api/relatorios/vendas${qs({ ...params, formato: 'csv' })}`,
  csvEstoque: () => '/api/relatorios/estoque?formato=csv',
}

export const moeda = (v) =>
  v === null || v === undefined || v === '' ? '—' : Number(v).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

export const capaDe = (livro) =>
  livro?.capa_arquivo ? `/api/uploads/${livro.capa_arquivo}` : livro?.capa_url || null

export const hoje = () => new Date().toLocaleDateString('sv-SE') // AAAA-MM-DD local
