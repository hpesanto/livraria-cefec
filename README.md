# Livraria CEFEC

Aplicação para registrar o catálogo, o estoque e as vendas da livraria espírita do CEFEC
(livros novos e usados).

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL 16 · React 18 + Vite · Nginx · Docker Compose

```
┌──────────── navegador (PC do balcão / celular) ────────────┐
│  React (SPA) — leitor USB ou câmera para código de barras   │
└──────────────────────────────┬─────────────────────────────┘
                               │ HTTP(S)
                     ┌─────────▼─────────┐
                     │ web (nginx)       │  serve o React e faz proxy de /api
                     └─────────┬─────────┘
                     ┌─────────▼─────────┐      BrasilAPI (CBL, Mercado Editorial)
                     │ api (FastAPI)     │ ───► Google Books · Open Library
                     └─────────┬─────────┘      (sugestão de dados pelo ISBN)
                     ┌─────────▼─────────┐
                     │ db (PostgreSQL)   │   volume: pgdata  ·  fotos: volume uploads
                     └───────────────────┘
```

## Como rodar

Pré-requisito: Docker Desktop (Windows/Mac) ou Docker Engine (Linux).

```bash
cp .env.example .env        # ajuste a senha do banco (e, opcional, a chave do Google Books)
docker compose up -d --build
```

- Aplicação: http://localhost:8080
- Documentação interativa da API (Swagger): http://localhost:8080/api/docs

### Verificar o ambiente

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1
```
Checa Docker/WSL, git, Python, Node e console UTF-8; se o Docker Desktop estiver fechado, abre e espera
o engine ficar pronto. `subir.bat` e `dev.bat` já fazem essa checagem antes de subir.

### Desenvolvimento com Docker (hot reload) — recomendado

`dev.bat` (ou `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build`):

- React com hot reload: http://localhost:5173
- API com `--reload` e Swagger: http://localhost:8000/api/docs
- Postgres: `localhost:5432` (só na própria máquina)

O código de `backend/app` e `frontend` é montado no container: salvar o arquivo já recarrega.

### Desenvolvimento (sem Docker para API/front)

```bash
docker compose up -d db
cd backend
python -m venv .venv && .venv/Scripts/activate      # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements-dev.txt
set DATABASE_URL=postgresql+psycopg://livraria:livraria@localhost:5432/livraria   # exponha a porta 5432 no compose
uvicorn app.main:app --reload                       # http://localhost:8000/api/docs
pytest                                              # testes (usam SQLite, não precisam do Postgres)

cd ../frontend
npm install
npm run dev                                         # http://localhost:5173 (proxy de /api para :8000)
```

## Funcionalidades do MVP

| Tela | O que faz |
|---|---|
| **Vender** (PDV) | Passe o leitor de código de barras (ou pesquise); escolha novo/usado; desconto; forma de pagamento (dinheiro, Pix, débito, crédito); finaliza e **dá baixa no estoque**. Lista as vendas do dia e permite **cancelar** (devolve ao estoque). |
| **Livros** | Pesquisa por título, autor/médium, **espírito**, editora, coleção ou ISBN, sem se importar com acentos. Cadastro com **busca automática pelo ISBN** e **foto do livro** (no celular abre a câmera). |
| **Estoque** | Quantidade por condição, entrada (compra/doação) com **custo médio ponderado**, inventário (ajuste), preço, estoque mínimo, localização na estante e histórico de movimentos. |
| **Relatórios** | Faturamento, custo, **margem bruta**, ticket médio, por forma de pagamento, novos × usados, por dia, mais vendidos; posição de estoque a custo e a preço de venda. Exporta CSV (abre no Excel). |

### Leitura do código de barras

- **Leitor USB/Bluetooth (recomendado no balcão):** funciona como teclado; basta o campo estar com foco. Custa ~R$ 100–200.
- **Câmera do celular/webcam:** botão 📷. Os navegadores **só liberam a câmera em HTTPS** (ou `localhost`).
  Para usar o celular na rede local, publique com HTTPS — a forma mais simples é colocar um
  [Caddy](https://caddyserver.com/) na frente do serviço `web`, ou usar um túnel (Cloudflare Tunnel / Tailscale).

### Sugestão de dados pelo ISBN

`GET /api/isbn/{codigo}` consulta em paralelo BrasilAPI, Google Books e Open Library, mescla os
resultados e aplica heurísticas para livros espíritas (separa médium × espírito, ex.:
`"Emmanuel (Espírito)"`, `"ditado pelo Espírito Manoel Philomeno de Miranda"`, e uma lista de
espíritos conhecidos em `backend/app/services/consulta_isbn.py`). Também sugere a categoria.
Os dados são **sugestão**: o operador confere antes de salvar. Se o ISBN já estiver cadastrado,
a tela oferece abrir o cadastro existente.

Livros usados antigos sem ISBN: deixe o ISBN vazio e use um **código interno** (ex.: `USADO-0042`).

## Estrutura

```
backend/
  app/
    main.py            # FastAPI, rotas e arquivos de upload
    models.py          # Livro, ItemEstoque, MovimentoEstoque, Venda, ItemVenda
    schemas.py         # contratos da API (Pydantic)
    routers/           # livros, estoque, vendas, relatorios
    services/          # isbn (validação), consulta_isbn (internet), estoque, texto
  tests/test_api.py
frontend/
  src/pages/           # Venda, Catalogo, LivroForm, Estoque, Relatorios
  src/components/BarcodeScanner.jsx
docs/PROPOSTA.md       # sugestões técnicas/funcionais e roadmap
docker-compose.yml
```

## Backup

```bash
docker compose exec db pg_dump -U livraria livraria > backup_$(date +%F).sql
```
Faça também cópia do volume `uploads` (fotos). Veja o roadmap em `docs/PROPOSTA.md`.
