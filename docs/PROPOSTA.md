# Livraria CEFEC — Proposta técnica e funcional

## 1. Objetivo do MVP
Registrar o catálogo de livros espíritas (novos e usados), controlar o estoque com baixa
automática na venda, conhecer a margem dos livros novos e ter relatórios de venda e estoque —
com cadastro rápido pelo código de barras.

## 2. Decisões técnicas

| Tema | Decisão | Por quê |
|---|---|---|
| Implantação | **Docker Compose** com 3 serviços: `db`, `api`, `web` | Sobe em qualquer máquina (PC da livraria, mini-PC, VPS) com um comando; volumes separam dados e fotos. |
| Backend | **FastAPI + SQLAlchemy 2 + Pydantic 2** | Tipagem, validação e Swagger automático; fácil de evoluir para app mobile (mesma API). |
| Banco | **PostgreSQL 16** | Transações com `SELECT … FOR UPDATE` na venda garantem que dois caixas não vendam o mesmo último exemplar. |
| Frontend | **React 18 + Vite**, CSS próprio, sem biblioteca de UI | Leve (~55 kB gzip; a biblioteca da câmera só carrega quando usada), roda em qualquer navegador moderno, responsivo para celular. |
| Proxy | **Nginx** serve o React e repassa `/api` | Um único endereço/porta, sem CORS; limite de upload de 20 MB para fotos. |
| Dinheiro | `NUMERIC(10,2)` + `Decimal` | Sem erros de arredondamento de ponto flutuante. |
| Pesquisa | Coluna `busca` normalizada (sem acentos, minúsculas) | "andre luiz" encontra "André Luiz". Evolução: `pg_trgm` para tolerar erros de digitação. |
| Fotos | Upload → corrige rotação do celular (EXIF) → reduz a 800 px JPEG | Fotos de 5 MB viram ~100 kB; volume `uploads`. Evolução: S3/MinIO. |

### Modelo de dados
- **Livro** (a obra): ISBN, código interno, título, subtítulo, autor/médium, **espírito**, editora,
  ano, edição, páginas, idioma, categoria, **coleção/série**, descrição, capa (URL sugerida ou foto).
- **ItemEstoque** (a obra numa condição): `NOVO` ou `USADO`, preço de venda, **custo médio**,
  quantidade, estoque mínimo, localização na estante. Um livro pode ter os dois.
- **MovimentoEstoque**: toda entrada, venda, cancelamento e ajuste fica registrado (auditoria).
- **Venda / ItemVenda**: forma de pagamento, desconto, total; o item **congela preço e custo**
  do momento, para que a margem histórica não mude quando o preço for reajustado.

### Regras de negócio implementadas
- Venda só é aceita se houver estoque; a baixa acontece na mesma transação.
- Cancelamento devolve os livros ao estoque (venda fica marcada, não é apagada).
- Entrada de livros novos com custo recalcula o **custo médio ponderado**.
- Inventário: informa-se a quantidade contada; a diferença vira movimento de ajuste.
- Livro é **inativado**, nunca apagado, para preservar o histórico.
- Usados/doados sem custo entram com margem de 100% e o relatório mostra quantos foram.

## 3. Código de barras e sugestão de dados

O código de barras de um livro é um EAN-13 iniciado por 978/979 — é o próprio ISBN-13.
A API aceita ISBN-10, ISBN-13 com hífens e leitura com add-on de preço (18 dígitos) e valida o dígito verificador.

Fontes consultadas em paralelo, com mescla campo a campo:
1. **BrasilAPI** `/api/isbn/v1/{isbn}` — agrega CBL (agência oficial do ISBN no Brasil desde 2020),
   Mercado Editorial, Open Library e Google Books. Melhor cobertura de editoras espíritas brasileiras
   (FEB, IDE, LEAL, Boa Nova, Petit, Lúmen, EME, Mundo Maior…).
2. **Google Books** — boa sinopse e capa. Recomenda-se uma **chave de API gratuita** (`GOOGLE_BOOKS_API_KEY`),
   porque sem chave a cota compartilhada costuma se esgotar.
3. **Open Library** — reserva aberta.

Heurísticas espíritas: separa médium × espírito quando a fonte traz `"Emmanuel (Espírito)"`,
quando um dos autores está na lista de espíritos conhecidos, ou quando a sinopse diz
"pelo Espírito X"/"ditado pelo Espírito X"; sugere categoria (Obras Básicas, Kardec, Romance, Mediúnico…).
**É sempre sugestão** — o operador confere.

Leitura:
- **Leitor USB** no balcão (mais rápido e barato; funciona como teclado).
- **Câmera** (html5-qrcode) no celular/webcam — exige **HTTPS** na rede (Caddy ou túnel).

## 4. Sugestões funcionais (além do pedido)
- **Código interno para usados sem ISBN** e, futuramente, impressão de **etiqueta com código de barras**
  próprio (ex.: `USADO-0042`) para colar no livro.
- **Localização na estante** e **estoque mínimo** com alerta de reposição.
- **Coleção/série** (ex.: série André Luiz) para pesquisa e recomendação ao frequentador.
- **Fechamento de caixa diário** por forma de pagamento (o relatório "Vendas de hoje" já ajuda).
- **Consignação** de editoras/distribuidoras (comum em livrarias de centros espíritas):
  controlar o que é próprio × consignado e gerar o acerto.
- **Doações de livros usados**: registrar origem e permitir triagem (vender, biblioteca, descartar).
- **Encomendas/reservas** de frequentadores para títulos sem estoque.
- **Preço sugerido** para usados (ex.: % do preço do novo) e **margem-alvo** para novos.
- **Fornecedores e pedidos de compra** (editora, nota de entrada, prazo).

## 5. Roadmap

| Fase | Entregas |
|---|---|
| **MVP (este código)** | Cadastro com ISBN + foto, pesquisa, PDV com baixa de estoque e cancelamento, entradas/inventário/custo médio, relatórios + CSV, Docker. |
| **1 — Operação segura** | ✅ Login com perfis (usuário × administrador), tela de boas-vindas, troca de senha obrigatória no 1º acesso, cadastro de usuários; ✅ usuário registrado na venda e nos movimentos de estoque; ✅ migrações com **Alembic**. ✅ **backup** agendado do Postgres + fotos com teste de restauração, criptografia, versões e envio ao Google Drive, e script de recuperação. Pendente: HTTPS (Caddy) — **necessário antes de expor fora da rede local**. |
| **2 — Balcão** | Fechamento de caixa; impressão de recibo/cupom não fiscal; etiquetas com código de barras para usados; cache local das consultas de ISBN. |
| **3 — Mobile** | **PWA** (instalável no celular, ícone, funciona como app) usando a mesma API; inventário pelo celular lendo códigos em sequência. App nativo só se houver necessidade real (ex.: modo offline completo). |
| **4 — Gestão** | Fornecedores, pedidos de compra, consignação, reservas, curva ABC, giro de estoque, painel de indicadores. |
| **5 — Integrações** | Pix com QR dinâmico (via PSP), catálogo público no site do CEFEC, e emissão fiscal **se** a natureza jurídica da livraria exigir (validar com o contador). |

## 6. Pontos a validar com a equipe da livraria
1. Quantos caixas/pontos de venda simultâneos e onde o sistema vai rodar (PC local × nuvem)?
2. Livros usados têm preço único por título ou cada exemplar tem preço/estado diferente?
   (Se for por exemplar, evoluímos `ItemEstoque` para registrar exemplares individuais.)
3. Há livros em consignação? Há necessidade fiscal (NF/cupom)?
4. Quais formas de pagamento e se há maquininha integrada.
5. Quem pode dar desconto e cancelar venda (define os perfis de acesso da Fase 1).
