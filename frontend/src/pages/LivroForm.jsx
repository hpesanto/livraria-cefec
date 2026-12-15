import { useEffect, useState } from 'react'
import { api, capaDe, moeda } from '../api.js'
import BarcodeScanner from '../components/BarcodeScanner.jsx'
import CameraFoto from '../components/CameraFoto.jsx'
import { reduzirArquivo } from '../imagem.js'
import { ehAdmin, useSessao } from '../sessao.js'

const VAZIO = {
  isbn: '', codigo_interno: '', titulo: '', subtitulo: '', autor: '', espirito: '', editora: '',
  ano_publicacao: '', edicao: '', paginas: '', idioma: '', categoria: '', colecao: '', descricao: '', capa_url: '',
}
const CATEGORIAS = ['Obras Básicas (Kardec)', 'Codificação / Kardec', 'Mediúnico', 'Romance Espírita',
  'Estudo / Doutrina', 'Evangelho', 'Mensagens', 'Biografia', 'Infantojuvenil', 'Autoajuda / Comportamento', 'Outros']

const limpar = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v === '' ? null : v]))

export default function LivroForm({ livroId, isbnInicial, ir }) {
  const { usuario } = useSessao()
  const [livro, setLivro] = useState({ ...VAZIO, isbn: isbnInicial || '' })
  const [itens, setItens] = useState([])
  const [novo, setNovo] = useState({ ativo: true, preco_venda: '', custo_unitario: '', quantidade_inicial: 1 })
  const [usado, setUsado] = useState({ ativo: false, preco_venda: '', quantidade_inicial: 1 })
  const [foto, setFoto] = useState(null)
  const [fotoPreview, setFotoPreview] = useState(null)
  const [msg, setMsg] = useState(null)
  const [erro, setErro] = useState(null)
  const [buscando, setBuscando] = useState(false)
  const [scanner, setScanner] = useState(false)
  const [camera, setCamera] = useState(false)
  const [categorias, setCategorias] = useState(CATEGORIAS)

  useEffect(() => {
    api.categorias().then((c) => setCategorias([...new Set([...CATEGORIAS, ...c])])).catch(() => {})
    if (livroId) carregar()
    else if (isbnInicial) buscarIsbn(isbnInicial)
  }, [livroId])

  const carregar = () =>
    api.livro(livroId).then((l) => {
      setLivro(Object.fromEntries(Object.keys(VAZIO).map((k) => [k, l[k] ?? ''])))
      setLivro((x) => ({ ...x, capa_arquivo: l.capa_arquivo }))
      setItens(l.itens_estoque)
    })

  const set = (campo) => (e) => setLivro({ ...livro, [campo]: e.target.value })

  async function buscarIsbn(codigo = livro.isbn) {
    if (!codigo) return
    setErro(null); setMsg(null); setBuscando(true)
    try {
      const s = await api.isbn(codigo)
      if (s.livro_existente_id && s.livro_existente_id !== livroId) {
        if (confirm(`"${s.titulo}" já está cadastrado. Abrir o cadastro existente?`)) {
          ir('livro', { livroId: s.livro_existente_id }); return
        }
      }
      if (!s.encontrado) { setMsg('Nada encontrado na internet para este código. Preencha manualmente.'); setLivro({ ...livro, isbn: s.isbn }); return }
      // Preenche só o que estiver vazio (não sobrescreve o que o usuário digitou)
      const novoLivro = { ...livro, isbn: s.isbn }
      for (const k of Object.keys(VAZIO)) if (!novoLivro[k] && s[k]) novoLivro[k] = String(s[k])
      setLivro(novoLivro)
      setMsg(`Sugestão preenchida a partir de: ${s.fontes.join(', ')}. Confira os dados antes de salvar.`)
    } catch (e) { setErro(e.message) } finally { setBuscando(false) }
  }

  function usarFoto(arquivo) {
    if (fotoPreview) URL.revokeObjectURL(fotoPreview)
    setFoto(arquivo)
    setFotoPreview(URL.createObjectURL(arquivo))
  }

  async function escolherFoto(e) {
    const f = e.target.files?.[0]
    e.target.value = '' // permite escolher o mesmo arquivo de novo
    if (!f) return
    try { usarFoto(await reduzirArquivo(f)) } catch (err) { setErro(err.message) }
  }

  async function salvar(e) {
    e.preventDefault()
    setErro(null)
    const dados = limpar({ ...livro })
    delete dados.capa_arquivo
    for (const k of ['ano_publicacao', 'paginas']) dados[k] = dados[k] ? Number(dados[k]) : null
    try {
      let salvo
      if (livroId) {
        salvo = await api.atualizarLivro(livroId, dados)
      } else {
        dados.estoque = []
        if (novo.ativo) dados.estoque.push({ condicao: 'NOVO', preco_venda: novo.preco_venda || 0,
          custo_unitario: novo.custo_unitario || null, quantidade_inicial: Number(novo.quantidade_inicial) || 0 })
        if (usado.ativo) dados.estoque.push({ condicao: 'USADO', preco_venda: usado.preco_venda || 0,
          quantidade_inicial: Number(usado.quantidade_inicial) || 0 })
        salvo = await api.criarLivro(dados)
      }
      if (foto) await api.enviarCapa(salvo.id, foto)
      ir('catalogo')
    } catch (e) { setErro(e.message) }
  }

  async function adicionarCondicao(condicao) {
    const preco = prompt(`Preço de venda (${condicao.toLowerCase()}):`, '0')
    if (preco === null) return
    try {
      await api.criarItemEstoque({ livro_id: livroId, condicao, preco_venda: preco.replace(',', '.'), quantidade_inicial: 0 })
      carregar()
    } catch (e) { setErro(e.message) }
  }

  const capa = fotoPreview || capaDe(livro)
  const temCondicao = (c) => itens.some((i) => i.condicao === c)

  return (
    <form className="form-livro" onSubmit={salvar}>
      <h2>{livroId ? 'Editar livro' : 'Novo livro'}</h2>

      <fieldset>
        <legend>Código de barras / ISBN</legend>
        <div className="barra">
          <input placeholder="Passe o leitor ou digite o ISBN e tecle Enter" value={livro.isbn} autoFocus={!livroId}
                 onChange={set('isbn')}
                 onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); buscarIsbn() } }} />
          <button type="button" onClick={() => setScanner(true)}>📷 Câmera</button>
          <button type="button" onClick={() => buscarIsbn()} disabled={buscando}>{buscando ? 'Buscando…' : '🔎 Buscar dados'}</button>
        </div>
        {msg && <p className="info">{msg}</p>}
        <p className="dica">Livro usado sem ISBN? Deixe em branco e use um código interno (ex.: USADO-0042).</p>
      </fieldset>

      <div className="grade-livro">
        <div className="capa-box">
          {capa ? <img src={capa} alt="capa" /> : <div className="sem-capa grande">📖</div>}
          <button type="button" onClick={() => setCamera(true)}>📸 Tirar foto</button>
          <label className="botao">
            🖼️ Escolher arquivo
            <input type="file" accept="image/*" hidden onChange={escolherFoto} />
          </label>
          {foto && <p className="dica">Foto pronta ({Math.max(1, Math.round(foto.size / 1024))} KB) — será gravada ao salvar.</p>}
        </div>

        <fieldset className="campos">
          <legend>Dados do livro</legend>
          <label className="largo">Título*<input required value={livro.titulo} onChange={set('titulo')} /></label>
          <label className="largo">Subtítulo<input value={livro.subtitulo} onChange={set('subtitulo')} /></label>
          <label>Autor / Médium<input value={livro.autor} onChange={set('autor')} /></label>
          <label>Espírito (autor espiritual)<input value={livro.espirito} onChange={set('espirito')} placeholder="ex.: Emmanuel" /></label>
          <label>Editora<input value={livro.editora} onChange={set('editora')} /></label>
          <label>Categoria
            <input list="categorias" value={livro.categoria} onChange={set('categoria')} />
            <datalist id="categorias">{categorias.map((c) => <option key={c} value={c} />)}</datalist>
          </label>
          <label>Coleção / Série<input value={livro.colecao} onChange={set('colecao')} /></label>
          <label>Código interno<input value={livro.codigo_interno} onChange={set('codigo_interno')} /></label>
          <label className="curto">Ano<input type="number" value={livro.ano_publicacao} onChange={set('ano_publicacao')} /></label>
          <label className="curto">Edição<input value={livro.edicao} onChange={set('edicao')} /></label>
          <label className="curto">Páginas<input type="number" value={livro.paginas} onChange={set('paginas')} /></label>
          <label className="curto">Idioma<input value={livro.idioma} onChange={set('idioma')} /></label>
          <label className="largo">Descrição / Sinopse<textarea rows={4} value={livro.descricao} onChange={set('descricao')} /></label>
        </fieldset>
      </div>

      {!livroId ? (
        <fieldset className="estoque-inicial">
          <legend>Preço e estoque inicial</legend>
          <div className="condicao">
            <label className="check"><input type="checkbox" checked={novo.ativo} onChange={(e) => setNovo({ ...novo, ativo: e.target.checked })} /> <b>Novo</b></label>
            {novo.ativo && <>
              <label>Preço de venda<input type="number" step="0.01" min="0" required value={novo.preco_venda} onChange={(e) => setNovo({ ...novo, preco_venda: e.target.value })} /></label>
              <label>Custo de aquisição<input type="number" step="0.01" min="0" value={novo.custo_unitario} onChange={(e) => setNovo({ ...novo, custo_unitario: e.target.value })} /></label>
              <label>Quantidade<input type="number" min="0" value={novo.quantidade_inicial} onChange={(e) => setNovo({ ...novo, quantidade_inicial: e.target.value })} /></label>
              {novo.preco_venda && novo.custo_unitario && (
                <span className="margem">Margem: {moeda(novo.preco_venda - novo.custo_unitario)} ({Math.round((1 - novo.custo_unitario / novo.preco_venda) * 100)}%)</span>
              )}
            </>}
          </div>
          <div className="condicao">
            <label className="check"><input type="checkbox" checked={usado.ativo} onChange={(e) => setUsado({ ...usado, ativo: e.target.checked })} /> <b>Usado</b></label>
            {usado.ativo && <>
              <label>Preço de venda<input type="number" step="0.01" min="0" required value={usado.preco_venda} onChange={(e) => setUsado({ ...usado, preco_venda: e.target.value })} /></label>
              <label>Quantidade<input type="number" min="0" value={usado.quantidade_inicial} onChange={(e) => setUsado({ ...usado, quantidade_inicial: e.target.value })} /></label>
            </>}
          </div>
        </fieldset>
      ) : (
        <fieldset>
          <legend>Estoque</legend>
          {itens.map((i) => (
            <p key={i.id}>
              <b>{i.condicao === 'NOVO' ? 'Novo' : 'Usado'}</b>: {i.quantidade} un · venda {moeda(i.preco_venda)}
              {i.custo_unitario && <> · custo médio {moeda(i.custo_unitario)}</>}
            </p>
          ))}
          {!temCondicao('NOVO') && <button type="button" onClick={() => adicionarCondicao('NOVO')}>+ Vender como novo</button>}
          {!temCondicao('USADO') && <button type="button" onClick={() => adicionarCondicao('USADO')}>+ Vender como usado</button>}
          <p className="dica">Entradas, ajustes e preços são feitos na tela Estoque.</p>
        </fieldset>
      )}

      {erro && <p className="erro">{erro}</p>}
      <div className="acoes">
        <button type="button" onClick={() => ir('catalogo')}>Voltar</button>
        {livroId && ehAdmin(usuario) && <button type="button" className="perigo" onClick={async () => {
          if (confirm('Inativar este livro? Ele sai do catálogo, mas o histórico de vendas é mantido.')) { await api.inativarLivro(livroId); ir('catalogo') }
        }}>Inativar</button>}
        <button className="primario" type="submit">Salvar</button>
      </div>

      {camera && <CameraFoto onFechar={() => setCamera(false)}
        onFoto={(f) => { setCamera(false); usarFoto(f) }} />}
      {scanner && <BarcodeScanner onFechar={() => setScanner(false)}
        onLeitura={(c) => { setScanner(false); setLivro((l) => ({ ...l, isbn: c })); buscarIsbn(c) }} />}
    </form>
  )
}
