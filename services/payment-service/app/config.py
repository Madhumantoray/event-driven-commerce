from shared.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "payment-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/payment_db"


settings = Settings()
