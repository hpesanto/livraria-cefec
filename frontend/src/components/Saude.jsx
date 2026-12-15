import { useCallback, useEffect, useState } from 'react'
import Icone from './Icone.jsx'
import { urlApi } from '../api.js'

// Indicadores de saúde do sistema no rodapé (consulta /api/health a cada 30 s).
const INTERVALO_MS = 30_000
const ESTADO = {
  ok: 'Funcionando',
  lento: 'Lento',
  aviso: 'Atenção',
  falha: 'Fora do ar',
  verificando: 'Verificando…',
}
const CURTO = { servidor: 'Servidor', banco: 'Banco', armazenamento: 'Fotos', internet: 'Internet', backup: 'Backup' }
const RESUMO = {
  ok: 'Tudo funcionando',
  aviso: 'Atenção em algum item',
  falha: 'Sistema com problema',
  verificando: 'Verificando…',
}

const hora = (iso) => (iso ? new Date(iso).toLocaleTimeString('pt-BR') : '—')

export default function Saude() {
  const [dados, setDados] = useState(null)
  const [aberto, setAberto] = useState(false)
  const [verificando, setVerificando] = useState(false)

  const verificar = useCallback(async () => {
    setVerificando(true)
    try {
      const r = await fetch(urlApi('/api/health'), { cache: 'no-store' })
      const j = await r.json() // 503 também traz o detalhe em JSON
      setDados(j)
    } catch {
      // nginx sem a API (502) ou aparelho sem rede
      setDados({
        status: 'falha',
        verificado_em: new Date().toISOString(),
        componentes: [{
          id: 'servidor', nome: 'Servidor', status: 'falha',
          detalhe: navigator.onLine ? 'O servidor não está respondendo' : 'Este aparelho está sem rede',
        }],
      })
    } finally {
      setVerificando(false)
    }
  }, [])

  useEffect(() => {
    verificar()
    const t = setInterval(verificar, INTERVALO_MS)
    const agora = () => verificar()
    window.addEventListener('focus', agora)
    window.addEventListener('online', agora)
    window.addEventListener('offline', agora)
    return () => {
      clearInterval(t)
      window.removeEventListener('focus', agora)
      window.removeEventListener('online', agora)
      window.removeEventListener('offline', agora)
    }
  }, [verificar])

  // como todo pop-up do sistema, o painel só fecha pelo × ou clicando de novo nos indicadores
  const geral = dados?.status ?? 'verificando'
  const componentes = dados?.componentes ?? []

  return (
    <div className="saude">
      <button type="button" className="saude-botao" onClick={() => setAberto((a) => !a)} aria-expanded={aberto}
              title="Situação do sistema — clique para detalhes">
        <span className={`indicador geral ${geral}`}><i aria-hidden="true" />{RESUMO[geral]}</span>
        {componentes.map((c) => (
          <span key={c.id} className={`indicador item ${c.status}`} title={`${c.nome}: ${c.detalhe}`}>
            <i aria-hidden="true" />{CURTO[c.id] ?? c.nome}
          </span>
        ))}
      </button>

      {aberto && (
        <div className="saude-painel" role="dialog" aria-label="Situação do sistema">
          <div className="saude-cabecalho">
            <b>Situação do sistema</b>
            <span className={`indicador ${geral}`}><i aria-hidden="true" />{RESUMO[geral]}</span>
            <button type="button" className="fechar" onClick={() => setAberto(false)} aria-label="Fechar" title="Fechar">
              <Icone nome="fechar" tamanho={18} />
            </button>
          </div>
          <ul>
            {componentes.map((c) => (
              <li key={c.id} className={c.status}>
                <i aria-hidden="true" />
                <div>
                  <b>{c.nome}</b> <span className="estado">{ESTADO[c.status] ?? c.status}</span>
                  <small>{c.detalhe}{c.latencia_ms != null && ` · ${c.latencia_ms} ms`}</small>
                </div>
              </li>
            ))}
          </ul>
          <div className="saude-rodape">
            <small>
              Verificado às {hora(dados?.verificado_em)}
              {dados?.versao && ` · versão ${dados.versao}`}
              {dados?.no_ar_desde && ` · no ar desde ${new Date(dados.no_ar_desde).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}`}
            </small>
            <button type="button" onClick={verificar} disabled={verificando}>
              {verificando ? 'Verificando…' : 'Verificar agora'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
