import { useEffect, useState } from 'react'
import { api } from '../api.js'

const LIMITE = 400
const VAZIA = { texto: '', autor: '', fonte: '', ativa: true }

// Cadastro das mensagens de acolhida sorteadas na tela de login (somente administrador)
export default function Mensagens() {
  const [mensagens, setMensagens] = useState([])
  const [form, setForm] = useState(null)
  const [erro, setErro] = useState(null)

  const carregar = () => api.mensagens().then(setMensagens).catch((e) => setErro(e.message))
  useEffect(() => { carregar() }, [])

  const corpo = (m) => ({ texto: m.texto, autor: m.autor || null, fonte: m.fonte || null, ativa: m.ativa })

  async function salvar(e) {
    e.preventDefault(); setErro(null)
    try {
      if (form.id) await api.atualizarMensagem(form.id, corpo(form))
      else await api.criarMensagem(corpo(form))
      setForm(null); carregar()
    } catch (err) { setErro(err.message) }
  }

  async function alternar(m) {
    setErro(null)
    try { await api.atualizarMensagem(m.id, corpo({ ...m, ativa: !m.ativa })); carregar() } catch (err) { setErro(err.message) }
  }

  async function excluir(m) {
    if (!confirm(`Excluir esta mensagem de vez?\n\n“${m.texto}”\n\nSe quiser só tirá-la do sorteio, use "Desativar".`)) return
    setErro(null)
    try { await api.excluirMensagem(m.id); carregar() } catch (err) { setErro(err.message) }
  }

  const ativas = mensagens.filter((m) => m.ativa).length

  return (
    <section>
      <div className="barra">
        <div style={{ flex: 1 }}>
          <h2 style={{ margin: 0 }}>Mensagens do login</h2>
          <small>Uma mensagem ativa é sorteada cada vez que a tela de entrada abre · {ativas} ativa(s)</small>
        </div>
        <button className="primario" onClick={() => { setErro(null); setForm({ ...VAZIA }) }}>+ Nova mensagem</button>
      </div>
      {erro && !form && <p className="erro">{erro}</p>}
      {mensagens.length > 0 && ativas === 0 && (
        <p className="info">Nenhuma mensagem ativa: o login mostra as máximas padrão do sistema.</p>
      )}

      <div className="lista-mensagens">
        {mensagens.map((m) => (
          <article key={m.id} className={`cartao-mensagem ${m.ativa ? '' : 'inativo'}`}>
            <blockquote>“{m.texto}”</blockquote>
            <p className="autoria">
              {m.autor ? `— ${m.autor}` : <em>sem autor</em>}
              {m.fonte && <small>{m.fonte}</small>}
            </p>
            <div className="rodape-cartao">
              <span className={`etiqueta ${m.ativa ? 'ativa' : 'alerta'}`}>{m.ativa ? 'No sorteio' : 'Desativada'}</span>
              <div className="acoes-linha">
                <button onClick={() => { setErro(null); setForm({ ...m, autor: m.autor || '', fonte: m.fonte || '' }) }}>Editar</button>
                <button onClick={() => alternar(m)}>{m.ativa ? 'Desativar' : 'Ativar'}</button>
                <button className="perigo" onClick={() => excluir(m)}>Excluir</button>
              </div>
            </div>
          </article>
        ))}
        {mensagens.length === 0 && <p className="vazio">Nenhuma mensagem cadastrada. O login usa as máximas padrão.</p>}
      </div>

      {form && (
        <div className="modal" onClick={() => setForm(null)}>
          <form className="modal-corpo formulario" onClick={(e) => e.stopPropagation()} onSubmit={salvar}>
            <h3>{form.id ? 'Editar mensagem' : 'Nova mensagem'}</h3>
            <label>Mensagem
              <textarea rows={4} autoFocus maxLength={LIMITE} value={form.texto}
                        onChange={(e) => setForm((f) => ({ ...f, texto: e.target.value }))}
                        placeholder="ex.: Fora da caridade não há salvação." />
              <small className={form.texto.length > LIMITE - 40 ? 'alerta-caps' : ''}>
                {form.texto.length}/{LIMITE} caracteres · mensagens curtas ficam mais bonitas na tela
              </small>
            </label>
            <div className="campos-duplos">
              <label>Autor <input value={form.autor} onChange={(e) => setForm((f) => ({ ...f, autor: e.target.value }))} placeholder="ex.: Allan Kardec, Emmanuel" /></label>
              <label>Fonte (obra, capítulo) <input value={form.fonte} onChange={(e) => setForm((f) => ({ ...f, fonte: e.target.value }))} placeholder="ex.: O Livro dos Espíritos, q. 625" /></label>
            </div>
            <label className="check"><input type="checkbox" checked={form.ativa} onChange={(e) => setForm((f) => ({ ...f, ativa: e.target.checked }))} /> Participa do sorteio no login</label>

            <div className="previa-login" aria-label="Prévia">
              <small>Prévia na tela de entrada</small>
              <blockquote>
                “{form.texto || 'Sua mensagem aparecerá aqui.'}”
                {form.autor && <cite>— {form.autor}</cite>}
                {form.fonte && <small className="fonte-mensagem">{form.fonte}</small>}
              </blockquote>
            </div>

            {erro && <p className="erro">{erro}</p>}
            <div className="acoes">
              <button type="button" onClick={() => setForm(null)}>Cancelar</button>
              <button className="primario" type="submit">Salvar</button>
            </div>
          </form>
        </div>
      )}
    </section>
  )
}
