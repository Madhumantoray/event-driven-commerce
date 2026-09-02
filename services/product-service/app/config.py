from shared.config import BaseServiceSettings

class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "product-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/product_db"

settings = Settings()
