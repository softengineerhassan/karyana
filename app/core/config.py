from functools import lru_cache
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -------------------------------
    # App
    # -------------------------------
    APP_NAME: str = "Zoovana Tenant Service"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "info"
    LOG_FORMAT: str = "console"


    # -------------------------------
    # Server bind settings
    # -------------------------------
    HOST: str = Field(default='127.0.0.1', env='HOST', description='Host to bind the Uvicorn server')
    PORT: int = Field(default=8090, env='PORT', description='Port to bind the Uvicorn server')

    # -------------------------------
    # Database (use POSTGRES_* envs instead of direct DATABASE_URL)
    # -------------------------------
    POSTGRES_USER: str = Field(..., env="POSTGRES_USER")
    POSTGRES_PASSWORD: str = Field(..., env="POSTGRES_PASSWORD")
    POSTGRES_HOST: str = Field(default='localhost', env="POSTGRES_HOST")
    POSTGRES_PORT: int = Field(default=5432, env="POSTGRES_PORT")
    POSTGRES_DB: str = Field(..., env="POSTGRES_DB")

    # Optional explicit sync URL (kept for migrations/fallback)
    DATABASE_URL_SYNC: Optional[str] = Field(None, description="Explicit sync DB URL")

    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 3600
    DB_ECHO: bool = False

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # -------------------------------
    # Redis
    # -------------------------------
    REDIS_URL: Optional[str] = None

    # -------------------------------
    # CORS
    # -------------------------------
    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:8080"
    )

    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["*"]
    CORS_ALLOW_HEADERS: list[str] = ["*"]

    @property
    def CORS_ORIGINS_LIST(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # -------------------------------
    # Auth Service Integration
    # -------------------------------
    AUTH_SERVICE_URL: str = Field(
        default="http://localhost:8000",
        description="Auth Service base URL"
    )
    AUTH_SERVICE_JWKS_URL: str = Field(
        default="http://localhost:8000/.well-known/jwks.json",
        description="Auth Service JWKS endpoint"
    )
    
    # Internal API Key for service-to-service authentication
    INTERNAL_API_KEY: Optional[str] = Field(
        default='a9qCEYyxaAmE6rZ-8LUyo6bAee7IHPsU6fJmG5PKjk0Q4V3vozRTh-jCrbtMfzgjRgxot0nmJp3qRU8i0fNLyg',
        description="Internal API key for service-to-service calls"
    )
    
    # -------------------------------
    # Shops Service Integration
    # -------------------------------
    SHOPS_SERVICE_URL: str = Field(
        default="http://localhost:8002",
        description="Shops Service base URL"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
