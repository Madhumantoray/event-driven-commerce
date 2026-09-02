from shared.config import BaseServiceSettings

class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "auth-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/auth_db"

settings = Settings()
