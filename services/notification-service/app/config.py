from shared.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    SERVICE_NAME: str = "notification-service"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/notification_db"


settings = Settings()
