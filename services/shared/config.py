from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseServiceSettings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str = "redis://redis:6379/0"
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:29092"
    SERVICE_NAME: str = "unknown"
    DEBUG: bool = False
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PRODUCT_SERVICE_URL: str = "http://product-service:8000"
    CART_SERVICE_URL: str = "http://cart-service:8000"
    INVENTORY_SERVICE_URL: str = "http://inventory-service:8000"
    PAYMENT_TIMEOUT_SECONDS: float = 1.0
    LOGIN_RATE_LIMIT: int = 10
    CHECKOUT_RATE_LIMIT: int = 20
    SEED_ADMIN: bool = True
    SEED_ADMIN_EMAIL: str = "admin@example.com"
    SEED_ADMIN_PASSWORD: str = "Admin1234!"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
