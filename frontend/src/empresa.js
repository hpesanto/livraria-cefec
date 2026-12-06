// Empresa responsável pela aplicação (exibida no rodapé de todas as telas)
export const EMPRESA = {
  marca: 'HP Tech',
  razaoSocial: 'HP Tech LTDA',
  responsavel: 'Herivelton Pereira',
  telefone: '(21) 98666-9533',
  email: 'herivelton.pereira@gmail.com',
}

export const telefoneLink = `tel:+55${EMPRESA.telefone.replace(/\D/g, '')}`
export const whatsappLink = `https://wa.me/55${EMPRESA.telefone.replace(/\D/g, '')}`
