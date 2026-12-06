import { createContext, useContext } from 'react'

// Usuário logado, disponível para qualquer tela: const { usuario } = useSessao()
export const SessaoContext = createContext({ usuario: null })
export const useSessao = () => useContext(SessaoContext)
export const ehAdmin = (u) => u?.perfil === 'ADMIN'

export const PERFIS = {
  OPERADOR: { rotulo: 'Usuário', descricao: 'Balcão: vende, cadastra livros, ajusta preços e estoque.' },
  ADMIN: { rotulo: 'Administrador', descricao: 'Tudo do usuário, mais relatórios e cadastro de usuários.' },
}

export function saudacao(data = new Date()) {
  const h = data.getHours()
  if (h >= 5 && h < 12) return { texto: 'Bom dia', emoji: '☀️' }
  if (h >= 12 && h < 18) return { texto: 'Boa tarde', emoji: '🌤️' }
  return { texto: 'Boa noite', emoji: '🌙' }
}

export const primeiroNome = (nome = '') => nome.trim().split(/\s+/)[0] || nome
export const inicial = (nome = '') => (nome.trim()[0] || '?').toUpperCase()

export function quando(iso) {
  if (!iso) return null
  const d = new Date(iso)
  const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  const hoje = new Date()
  const ontem = new Date(); ontem.setDate(hoje.getDate() - 1)
  if (d.toDateString() === hoje.toDateString()) return `hoje às ${hora}`
  if (d.toDateString() === ontem.toDateString()) return `ontem às ${hora}`
  return `em ${d.toLocaleDateString('pt-BR')} às ${hora}`
}

// Mensagens da tela de entrada: vêm do banco (cadastradas pelo administrador em "Mensagens").
// Esta lista é só a reserva, usada se o servidor não responder ou não houver mensagem ativa.
export const MAXIMAS = [
  { texto: 'Fora da caridade não há salvação.', autor: 'Allan Kardec' },
  { texto: 'Nascer, morrer, renascer ainda e progredir sem cessar, tal é a lei.', autor: 'Allan Kardec' },
  { texto: 'Amai-vos e instruí-vos.', autor: 'O Espírito de Verdade' },
  { texto: 'Reconhece-se o verdadeiro espírita pela sua transformação moral.', autor: 'Allan Kardec' },
]

// Lembra o último usuário neste aparelho (só login e primeiro nome, nunca a senha)
const CHAVE_LEMBRAR = 'cefec.ultimoUsuario'
export function lerLembrado() {
  try { return JSON.parse(localStorage.getItem(CHAVE_LEMBRAR)) || null } catch { return null }
}
export function lembrar(usuario) {
  try { localStorage.setItem(CHAVE_LEMBRAR, JSON.stringify({ login: usuario.login, nome: primeiroNome(usuario.nome) })) } catch { /* modo privado */ }
}
export function esquecer() {
  try { localStorage.removeItem(CHAVE_LEMBRAR) } catch { /* modo privado */ }
}
