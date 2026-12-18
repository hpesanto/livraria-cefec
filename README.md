# Livraria Leopoldo Machado

Aplicação para registrar o catálogo, o estoque e as vendas da Livraria Leopoldo Machado,
a livraria espírita do CEFEC — Centro Espírita Fé, Esperança e Caridade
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

### Publicar dentro do site do CEFEC (`/livraria`)

No servidor do site do CEFEC, a livraria roda como mais uma aplicação atrás do mesmo Caddy
e aparece em `https://<domínio do CEFEC>/livraria/`. No `.env` da livraria:

```ini
BASE_PATH=/livraria/
WEB_PORT=127.0.0.1:8082
```

`docker compose up -d --build` e, no Caddy, o arquivo do site do CEFEC encaminha `/livraria/*`
para a porta 8082 (modelo e passo a passo no `DEPLOY.md` do repositório `cefec-site`).
Sem `BASE_PATH`, a aplicação continua na raiz do domínio, como no computador do balcão.

## Acesso e perfis

| Perfil | Pode |
|---|---|
| **Usuário** (balcão) | Vender, cadastrar e editar livros, alterar preços, entradas/inventário de estoque, cancelar **as próprias vendas do dia**. |
| **Administrador** | Tudo do usuário + **relatórios**, **cadastro de usuários**, cancelar qualquer venda, inativar livros. |

- **Primeiro acesso:** ao subir pela primeira vez, a API cria o administrador definido em `ADMIN_LOGIN` /
  `ADMIN_SENHA` no `.env` (sem `ADMIN_SENHA`, a senha aparece em `docker compose logs api`). A senha é
  provisória: o sistema pede para criar uma senha pessoal no primeiro login.
- **Novos usuários:** tela **Usuários** (administrador) → *Novo usuário*. O sistema sugere o login e gera uma
  senha provisória fácil de ditar; a pessoa troca no primeiro acesso.
- **Esqueceu a senha:** o administrador clica em *Nova senha* no cartão da pessoa.
- **Segurança:** senhas com bcrypt; sessão em cookie httpOnly/SameSite (12 h, `SESSAO_HORAS`); bloqueio de 5 min
  após 5 senhas erradas; trocar senha, mudar perfil ou desativar encerra as sessões abertas da pessoa.
  Defina `SECRET_KEY` no `.env` (veja `.env.example`). Cada venda e movimento de estoque registra quem fez.

## Mensagens da tela de entrada

A frase exibida no login é sorteada entre as mensagens **ativas** cadastradas pelo administrador na tela
**Mensagens** (texto, autor e fonte, com prévia de como fica no login). Desativar tira do sorteio sem apagar.
O sistema já vem com 4 máximas da Codificação (domínio público); se nenhuma estiver ativa ou o servidor não
responder, o login usa essas mesmas máximas como reserva.

## Situação do sistema (health check)

O rodapé mostra, em todas as telas, um indicador por componente — **Servidor**, **Banco**, **Fotos**
(espaço/permissão da pasta de fotos) e **Internet** (fontes de ISBN) e **Backup** — atualizado a cada 30 s; clique para
ver detalhes e tempos de resposta. Verde = ok, amarelo = lento/atenção, vermelho piscando = fora do ar.

`GET /api/health` (público) devolve o mesmo em JSON: **200** se servidor e banco estão ok (sem internet o
balcão continua vendendo) e **503** se o banco cair. O Docker usa esse endpoint: `docker compose ps` mostra
`healthy`/`unhealthy`, e o `web` só sobe depois que a API está saudável.

## Migrações do banco (Alembic)

A API aplica as migrações sozinha ao iniciar. Para criar uma nova depois de mudar `models.py`:

```powershell
docker compose run --rm -v "${PWD}\backend:/app" api alembic revision --autogenerate -m descricao_curta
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
    routers/           # livros, estoque, vendas, relatorios, usuarios, mensagens, backups, saude
    services/          # isbn (validação), consulta_isbn (internet), estoque, texto
  tests/test_api.py
backup/                # serviço de backup (servico.py) e restauração (restaurar.py)
frontend/
  src/pages/           # Venda, Catalogo, LivroForm, Estoque, Relatorios
  src/components/BarcodeScanner.jsx
docs/PROPOSTA.md       # sugestões técnicas/funcionais e roadmap
docker-compose.yml
```

## Backup e recuperação

O serviço `backup` (container próprio) faz, na hora agendada ou quando o administrador pede na tela **Backup**:

1. cópia do banco (`pg_dump`) e das fotos dos livros;
2. **teste de restauração** da cópia num banco temporário (prova que o arquivo serve);
3. pacote único `livraria-AAAA-MM-DD_HHMMSS.tar.gz` com um manifesto (versão do banco, quantidade de
   registros por tabela, checksums), **criptografado** (AES-256) quando há `BACKUP_SENHA` (`.gpg`);
4. envio para a nuvem (Google Drive, OneDrive… via [rclone](https://rclone.org));
5. limpeza das versões antigas: guarda `BACKUP_MANTER_LOCAL` aqui e `BACKUP_MANTER_NUVEM` na nuvem.

Tudo é configurado no `.env` (veja as variáveis `BACKUP_*` no `.env.example`): agenda no formato cron
(`0 22 * * *` = todo dia às 22h), quantidade de versões, destino e senha. A tela **Backup** mostra a
configuração, o próximo horário, o histórico (com o motivo de cada falha) e permite baixar os arquivos.
O rodapé ganha o indicador **Backup** (amarelo se atrasado ou só local; vermelho se falhou ou o serviço parou).
Depois de mudar o `.env`: `docker compose up -d backup`.

### Enviar para o Google Drive

O Google não aceita usuário e senha em programas; a autorização é feita uma vez no navegador:

```powershell
.\autorizar-backup.bat
```

O navegador abre, você entra com a conta Google que vai guardar os backups e clica em **Permitir**. O acesso
fica restrito aos arquivos criados pelo backup (escopo `drive.file`). O script grava a autorização, define
`BACKUP_DESTINO=gdrive:LivrariaCEFEC/Backups` e, se faltar, gera a `BACKUP_SENHA`.
**Guarde a BACKUP_SENHA fora deste computador** (gerenciador de senhas): sem ela, os backups não abrem.

**OneDrive** (ou outro provedor do rclone): `docker compose run --rm backup rclone config`, crie um remoto
chamado `onedrive` (responda *n* em "auto config" e siga a instrução de rodar `rclone authorize "onedrive"`
num computador com navegador), depois `BACKUP_DESTINO=onedrive:LivrariaCEFEC/Backups` no `.env`.

### Recuperar tudo (perda do banco ou computador novo)

1. Instale o Docker Desktop e baixe o sistema: `git clone https://github.com/hpesanto/livraria-cefec.git`
2. Crie o `.env` a partir do `.env.example` com a **mesma `BACKUP_SENHA`** (e `BACKUP_DESTINO`, se for baixar da nuvem).
3. Copie o arquivo de backup para `backups\arquivos\` — ou, para baixar da nuvem, rode antes `autorizar-backup.bat`.
4. Rode `restaurar.bat` (ou `restaurar.bat -DaNuvem`) e escolha o backup.

O script faz um backup de segurança do estado atual (`…-seguranca`, dá para desfazer), para a aplicação,
recria o banco, restaura, **confere as contagens com o manifesto**, repõe as fotos e sobe tudo de novo (as
migrações pendentes são aplicadas automaticamente). Para só conferir um backup sem mexer no sistema:

```powershell
.\restaurar.bat -Banco livraria_teste
```
