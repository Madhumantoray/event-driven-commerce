from shared.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "order-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/order_db"


settings = Settings()
