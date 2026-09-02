from shared.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "cart-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/cart_db"


settings = Settings()
