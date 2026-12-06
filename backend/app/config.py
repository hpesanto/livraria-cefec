from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://livraria:livraria@db:5432/livraria"
    upload_dir: str = "/data/uploads"
    # Opcional: chave da Google Books API (aumenta a cota diária de consultas)
    google_books_api_key: str | None = None
    # Tempo máximo (s) de cada consulta externa de ISBN
    isbn_timeout: float = 6.0
    cors_origins: str = "*"
    # Health check: testa se a internet (fontes de ISBN) está acessível
    verificar_internet: bool = True
    # Pasta compartilhada com o serviço de backup (estado.json e arquivos). Vazio = sem backup.
    backup_dir: str | None = None

    # ---- Segurança / login ----
    # Chave que assina as sessões. Sem ela, uma chave temporária é gerada e todos
    # precisam entrar de novo sempre que a API reinicia.
    secret_key: str | None = None
    sessao_horas: int = 12                 # duração de um "turno" logado
    tentativas_login: int = 5              # erros seguidos antes de bloquear o login
    bloqueio_minutos: int = 5
    # Primeiro administrador, criado só quando não existe nenhum usuário.
    admin_login: str = "admin"
    admin_nome: str = "Administrador"
    admin_senha: str | None = None         # sem senha: uma é gerada e mostrada no log da API


settings = Settings()
