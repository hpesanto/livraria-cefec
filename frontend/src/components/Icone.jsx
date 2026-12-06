// Ícones de traço (SVG inline, herdam a cor do texto). Para um novo ícone, acrescente
// os caminhos (viewBox 24x24) em ICONES e use <Icone nome="..." />.
const ICONES = {
  venda: [<circle key="a" cx="9" cy="20" r="1.4" />, <circle key="b" cx="18" cy="20" r="1.4" />,
    'M2 3h3l2.6 12.2a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 2-1.5L22 7H6.2'],
  livros: ['M2 4.5h6a4 4 0 0 1 4 4V21a3 3 0 0 0-3-3H2z', 'M22 4.5h-6a4 4 0 0 0-4 4V21a3 3 0 0 1 3-3h7z'],
  estoque: ['M21 8 12 3 3 8v8l9 5 9-5z', 'm3 8 9 5 9-5', 'M12 13v8', 'm7.5 5.5 9 5'],
  relatorios: ['M3 3v18h18', 'M8 17v-5', 'M13 17V8', 'M18 17v-8'],
  usuarios: [<circle key="a" cx="9" cy="7.5" r="3.5" />, 'M2.5 21v-1.5A5.5 5.5 0 0 1 8 14h2a5.5 5.5 0 0 1 5.5 5.5V21',
    'M16 4.2a3.5 3.5 0 0 1 0 6.6', 'M21.5 21v-1.5a5.5 5.5 0 0 0-3.5-5.1'],
  mensagens: ['M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z', 'M8 8.5h8', 'M8 12.5h5'],
  backup: ['M7 18a5 5 0 0 1-.9-9.9A6 6 0 0 1 17.7 9 4.5 4.5 0 0 1 17.5 18', 'M12 21v-8', 'm8.5 16 3.5-3.5 3.5 3.5'],
  menu: ['M3 6h18', 'M3 12h18', 'M3 18h18'],
  recolher: ['m11 17-5-5 5-5', 'm18 17-5-5 5-5'],
  expandir: ['m13 17 5-5-5-5', 'm6 17 5-5-5-5'],
  fechar: ['M18 6 6 18', 'm6 6 12 12'],
  chave: [<circle key="a" cx="7.5" cy="15.5" r="4.5" />, 'M10.7 12.3 21 2', 'm16 7 3 3', 'm14 9 2 2'],
  sair: ['M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4', 'm16 17 5-5-5-5', 'M21 12H9'],
}

export default function Icone({ nome, tamanho = 20 }) {
  return (
    <svg className="icone" width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      {(ICONES[nome] ?? []).map((p, i) => (typeof p === 'string' ? <path key={i} d={p} /> : p))}
    </svg>
  )
}
