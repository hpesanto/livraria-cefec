// Prefixo da aplicação: "" na raiz do domínio, "/livraria" quando publicada em subpasta
// (BASE_PATH no build). Todos os endereços da API passam por aqui.
const BASE = import.meta.env.BASE_URL.replace(/\/$/, '')
// Use sempre urlApi() para chamar a API fora de req() — nunca '/api/...' direto.
export const urlApi = (caminho) => `${BASE}${caminho}`
const url = urlApi

// A sessão fica num cookie httpOnly: o navegador envia sozinho em toda chamada a /api.
// Quando a API responde 401 (sessão expirada/encerrada), avisamos o App para voltar ao login.
async function req(metodo, caminho, corpo, { form = false, semAvisoSessao = false } = {}) {
  const opts = { method: metodo, headers: {}, credentials: 'same-origin' }
  if (corpo !== undefined) {
    if (form) opts.body = corpo
    else {
      opts.headers['Content-Type'] = 'application/json'
      opts.body = JSON.stringify(corpo)
    }
  }
  let r
  try {
    r = await fetch(url(caminho), opts)
  } catch {
    throw new Error('Não foi possível falar com o servidor. Verifique a conexão e tente de novo.')
  }
  if (r.status === 401 && !semAvisoSessao) window.dispatchEvent(new Event('sessao-expirada'))
  if (r.status === 204) return null
  const dados = await r.json().catch(() => null)
  if (!r.ok) {
    let msg = dados?.detail ?? `Erro ${r.status}`
    if (Array.isArray(msg)) msg = msg.map((e) => `${e.loc?.slice(-1)}: ${e.msg}`).join('; ')
    const erro = new Error(msg)
    erro.status = r.status
    throw erro
  }
  return dados
}

const qs = (p) => {
  const s = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  return s.toString() ? `?${s}` : ''
}

export const api = {
  // login / sessão
  login: (d) => req('POST', '/api/auth/login', d, { semAvisoSessao: true }),
  logout: () => req('POST', '/api/auth/logout', undefined, { semAvisoSessao: true }),
  eu: () => req('GET', '/api/auth/eu', undefined, { semAvisoSessao: true }),
  trocarSenha: (d) => req('POST', '/api/auth/trocar-senha', d),
  // usuários (administrador)
  usuarios: () => req('GET', '/api/usuarios'),
  criarUsuario: (d) => req('POST', '/api/usuarios', d),
  atualizarUsuario: (id, d) => req('PUT', `/api/usuarios/${id}`, d),
  redefinirSenha: (id, d) => req('POST', `/api/usuarios/${id}/redefinir-senha`, d),
  // mensagens do login (sorteio público; cadastro só administrador)
  mensagemAleatoria: () => req('GET', '/api/mensagens/aleatoria', undefined, { semAvisoSessao: true }),
  mensagens: () => req('GET', '/api/mensagens'),
  criarMensagem: (d) => req('POST', '/api/mensagens', d),
  atualizarMensagem: (id, d) => req('PUT', `/api/mensagens/${id}`, d),
  excluirMensagem: (id) => req('DELETE', `/api/mensagens/${id}`),
  // backup (administrador)
  backups: () => req('GET', '/api/backups'),
  backupAgora: () => req('POST', '/api/backups/agora'),
  urlBackup: (nome) => url(`/api/backups/arquivos/${encodeURIComponent(nome)}`),
  // livros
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
    return req('POST', `/api/livros/${id}/capa`, f, { form: true })
  },
  // estoque e vendas
  estoque: (params = {}) => req('GET', `/api/estoque${qs(params)}`),
  criarItemEstoque: (d) => req('POST', '/api/estoque', d),
  atualizarItemEstoque: (id, d) => req('PUT', `/api/estoque/${id}`, d),
  entrada: (id, d) => req('POST', `/api/estoque/${id}/entrada`, d),
  ajuste: (id, d) => req('POST', `/api/estoque/${id}/ajuste`, d),
  movimentos: (id) => req('GET', `/api/estoque/${id}/movimentos`),
  vender: (d) => req('POST', '/api/vendas', d),
  vendas: (params = {}) => req('GET', `/api/vendas${qs(params)}`),
  cancelarVenda: (id) => req('POST', `/api/vendas/${id}/cancelar`),
  // relatórios (administrador)
  relVendas: (params = {}) => req('GET', `/api/relatorios/vendas${qs(params)}`),
  relEstoque: () => req('GET', '/api/relatorios/estoque'),
  csvVendas: (params = {}) => url(`/api/relatorios/vendas${qs({ ...params, formato: 'csv' })}`),
  csvEstoque: () => url('/api/relatorios/estoque?formato=csv'),
}

export const moeda = (v) =>
  v === null || v === undefined || v === '' ? '—' : Number(v).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

export const capaDe = (livro) =>
  livro?.capa_arquivo ? url(`/api/uploads/${livro.capa_arquivo}`) : livro?.capa_url || null

export const hoje = () => new Date().toLocaleDateString('sv-SE') // AAAA-MM-DD local
