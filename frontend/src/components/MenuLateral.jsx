import Icone from './Icone.jsx'

// Menu lateral. Para criar uma opção nova: acrescente um item numa seção (ou uma seção nova),
// com o ícone em Icone.jsx, e a página correspondente em App.jsx.
// admin: true = seção visível só para o administrador.
export const SECOES = [
  {
    titulo: 'Balcão',
    itens: [
      { id: 'venda', rotulo: 'Vender', icone: 'venda' },
      { id: 'catalogo', rotulo: 'Livros', icone: 'livros' },
      { id: 'estoque', rotulo: 'Estoque', icone: 'estoque' },
    ],
  },
  {
    titulo: 'Administração',
    admin: true,
    itens: [
      { id: 'relatorios', rotulo: 'Relatórios', icone: 'relatorios' },
      { id: 'usuarios', rotulo: 'Usuários', icone: 'usuarios' },
      { id: 'mensagens', rotulo: 'Mensagens', icone: 'mensagens' },
      { id: 'backup', rotulo: 'Backup', icone: 'backup' },
    ],
  },
]

export const secoesVisiveis = (admin) => SECOES.filter((s) => admin || !s.admin)

// recolhido: só ícones (telas médias/desktop). aberto: gaveta por cima da tela (celular).
export default function MenuLateral({ secoes, atual, onIr, recolhido, onRecolher, aberto, onFechar }) {
  return (
    <>
      {aberto && <div className="menu-fundo" onClick={onFechar} aria-hidden="true" />}
      <aside className={`menu-lateral ${recolhido ? 'recolhido' : ''} ${aberto ? 'aberto' : ''}`} aria-label="Menu principal">
        <nav>
          {secoes.map((s) => (
            <div key={s.titulo} className="menu-secao">
              <span className="menu-titulo">{s.titulo}</span>
              {s.itens.map((item) => (
                <button key={item.id} className={atual === item.id ? 'ativo' : ''} title={recolhido ? item.rotulo : undefined}
                        aria-current={atual === item.id ? 'page' : undefined} onClick={() => onIr(item.id)}>
                  <Icone nome={item.icone} />
                  <span>{item.rotulo}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>
        <button className="menu-recolher" onClick={onRecolher} title={recolhido ? 'Expandir menu' : 'Recolher menu'}>
          <Icone nome={recolhido ? 'expandir' : 'recolher'} />
          <span>Recolher menu</span>
        </button>
      </aside>
    </>
  )
}
