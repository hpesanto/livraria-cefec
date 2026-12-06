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


settings = Settings()
