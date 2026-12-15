import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

const quando = (iso) => (iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—')
const tamanho = (b) => (b == null ? '—' : b < 1024 * 1024 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`)
const MOTIVO = { agendado: 'Agendado', seguranca: 'Antes de restaurar' }
const motivo = (m) => MOTIVO[m] ?? (m?.startsWith('manual') ? `Manual ${m.slice(6).trim()}` : m || '—')

// "0 22 * * *" -> "Todo dia às 22:00" (casos comuns; o resto mostra a expressão)
function agendaLegivel(a) {
  const p = (a || '').trim().split(/\s+/)
  if (p.length !== 5) return a
  const [min, hora, dia, mes, sem] = p
  const hh = /^\d+$/.test(hora) && /^\d+$/.test(min) ? `${hora.padStart(2, '0')}:${min.padStart(2, '0')}` : null
  if (!hh) return a
  if (dia === '*' && mes === '*' && sem === '*') return `Todo dia às ${hh}`
  if (dia === '*' && mes === '*' && sem === '1-5') return `De segunda a sexta às ${hh}`
  const dias = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado']
  if (dia === '*' && mes === '*' && /^[0-6]$/.test(sem)) return `Toda(o) ${dias[+sem]} às ${hh}`
  return a
}

// Backup do banco e das fotos (somente administrador). A configuração fica no .env.
export default function Backup() {
  const [dados, setDados] = useState(null)
  const [erro, setErro] = useState(null)
  const [aviso, setAviso] = useState(null)
  const [pedindo, setPedindo] = useState(false)
  const timer = useRef(null)

  const carregar = () => api.backups().then((d) => { setDados(d); setErro(null); return d }).catch((e) => setErro(e.message))

  useEffect(() => {
    carregar()
    return () => clearTimeout(timer.current)
  }, [])

  // enquanto há backup pedido ou em andamento, atualiza a cada 2 s
  useEffect(() => {
    clearTimeout(timer.current)
    if (dados && (dados.em_andamento || dados.pedido_pendente)) timer.current = setTimeout(carregar, 2000)
  }, [dados])

  async function agora() {
    setPedindo(true); setErro(null); setAviso(null)
    try {
      const r = await api.backupAgora()
      setAviso(r.mensagem)
      await carregar()
    } catch (e) { setErro(e.message) } finally { setPedindo(false) }
  }

  if (!dados) return <section>{erro ? <p className="erro">{erro}</p> : <p className="vazio">Carregando…</p>}</section>

  const c = dados.config || {}
  const ok = dados.ultimo_sucesso
  const ocupado = !!(dados.em_andamento || dados.pedido_pendente)
  const saude = dados.saude || {}

  return (
    <section>
      <div className="barra">
        <div style={{ flex: 1 }}>
          <h2 style={{ margin: 0 }}>Backup</h2>
          <small>Cópia do banco de dados e das fotos, testada e guardada em versões</small>
        </div>
        <button className="primario" onClick={agora} disabled={ocupado || pedindo || !dados.servico_ativo}>
          {ocupado ? 'Backup em andamento…' : 'Fazer backup agora'}
        </button>
      </div>

      {erro && <p className="erro">{erro}</p>}
      {aviso && !ocupado && <p className="info">{aviso}</p>}
      {dados.erro_config && <p className="erro">{dados.erro_config}</p>}
      {!dados.servico_ativo && <p className="erro">O serviço de backup está parado. No servidor, rode: <code>docker compose up -d backup</code></p>}
      {dados.em_andamento && (
        <p className="info backup-andamento"><i aria-hidden="true" /> {dados.em_andamento.etapa}…</p>
      )}
      {saude.status && saude.status !== 'ok' && !dados.em_andamento && (
        <p className={saude.status === 'falha' ? 'erro' : 'aviso-backup'}>{saude.detalhe}</p>
      )}

      <div className="cards">
        <div>
          <small>Último backup bem-sucedido</small>
          <b>{ok ? quando(ok.fim) : 'Nenhum ainda'}</b>
          {ok && <small>{tamanho(ok.tamanho)} · {ok.verificado ? 'restauração testada ✓' : 'sem teste de restauração'}</small>}
        </div>
        <div>
          <small>Próximo backup</small>
          <b>{dados.proximas[0] ? quando(dados.proximas[0]) : '—'}</b>
          <small>{agendaLegivel(c.agenda)}</small>
        </div>
        <div>
          <small>Nuvem</small>
          <b>{c.destino ? (c.provedor === 'gdrive' ? 'Google Drive' : c.provedor) : 'Não configurada'}</b>
          <small>{c.destino ? `${c.destino} · guarda ${c.manter_nuvem} versões` : 'cópias só neste computador'}</small>
        </div>
        <div>
          <small>Neste computador</small>
          <b>{dados.arquivos.length} arquivo(s)</b>
          <small>guarda {c.manter_local ?? '—'} versões · {c.criptografado ? 'criptografado 🔒' : 'sem criptografia'}</small>
        </div>
      </div>

      <h3>Arquivos neste computador</h3>
      {dados.arquivos.length === 0 ? <p className="vazio">Nenhum arquivo de backup ainda.</p> : (
        <table className="tabela responsiva">
          <thead><tr><th>Arquivo</th><th>Tamanho</th><th>Criado em</th><th /></tr></thead>
          <tbody>
            {dados.arquivos.map((a) => (
              <tr key={a.nome}>
                <td className="titulo-linha">
                  <code>{a.nome}</code>{' '}
                  {a.criptografado && <span className="etiqueta">🔒</span>}{' '}
                  {a.seguranca && <span className="etiqueta alerta">antes de restaurar</span>}
                </td>
                <td data-rotulo="Tamanho">{tamanho(a.tamanho)}</td>
                <td data-rotulo="Criado em">{quando(a.criado_em)}</td>
                <td className="acoes-linha"><a href={api.urlBackup(a.nome)} download>Baixar</a></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h3>Histórico</h3>
      {dados.historico.length === 0 ? <p className="vazio">Nenhuma execução registrada.</p> : (
        <table className="tabela responsiva">
          <thead><tr><th>Início</th><th>Motivo</th><th>Resultado</th><th>Duração</th><th>Detalhes</th></tr></thead>
          <tbody>
            {dados.historico.map((h) => (
              <tr key={h.inicio}>
                <td className="titulo-linha">{quando(h.inicio)}</td>
                <td data-rotulo="Motivo">{motivo(h.motivo)}</td>
                <td data-rotulo="Resultado"><span className={`etiqueta ${h.status === 'ok' ? 'ativa' : 'alerta'}`}>{h.status === 'ok' ? 'OK' : 'Falhou'}</span></td>
                <td data-rotulo="Duração">{h.duracao_s != null ? `${h.duracao_s} s` : '—'}</td>
                <td className="detalhe-linha">
                  {h.status === 'ok'
                    ? <small>{tamanho(h.tamanho)} · {h.fotos} foto(s) · {h.enviado_nuvem ? 'enviado à nuvem' : 'só local'}</small>
                    : <small className="erro-texto">Etapa “{h.etapa}”: {h.mensagem}</small>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <details className="ajuda-backup">
        <summary>Como recuperar tudo a partir de um backup</summary>
        <ol>
          <li>Num computador com Docker, baixe o sistema (<code>git clone</code>) e crie o <code>.env</code> com a mesma <b>BACKUP_SENHA</b>.</li>
          <li>Copie o arquivo de backup para a pasta <code>backups\arquivos</code> (ou use <code>restaurar.bat -DaNuvem</code>).</li>
          <li>Rode <code>restaurar.bat</code> e escolha o backup. O sistema volta com livros, estoque, vendas, usuários e fotos.</li>
        </ol>
        <p className="dica">A agenda, as versões guardadas e o destino na nuvem são ajustados no arquivo <code>.env</code> do servidor (variáveis BACKUP_*).</p>
      </details>
    </section>
  )
}
