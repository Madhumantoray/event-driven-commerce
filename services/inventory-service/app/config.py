from shared.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "inventory-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/inventory_db"


settings = Settings()
