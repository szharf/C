# BankAgent Engine Configuration Module

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
import json


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "BankAgentEngine"
    app_version: str = "1.0.0"
    debug: bool = True
    environment: str = "development"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/bae"
    database_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # DeepSeek API
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    # OCR Provider
    ocr_provider: str = "zhipuai"  # "zhipuai" (默认) or "paddleocr"（需手动启用）
    zhipu_api_key: str = ""  # ZhipuAI API Key for GLM-4.6V
    zhipu_model: str = "glm-4.6v-flash"  # ZhipuAI model: glm-4.6v-flash, glm-4v, glm-4v-plus
    zhipu_thinking_enabled: bool = False  # Enable thinking mode for better reasoning

    # CORS
    cors_origins: str = '["http://localhost:5173","http://localhost:3000"]'

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from JSON string"""
        try:
            return json.loads(self.cors_origins)
        except Exception:
            return ["http://localhost:5173", "http://localhost:3000"]

    # JWT
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # File Storage
    upload_dir: str = "./uploads"
    max_upload_size: int = 10485760  # 10MB

    # LangGraph
    langgraph_tracing: bool = False
    langgraph_api_key: str = ""

    # Testing & Tolerance (测试模式容错配置)
    test_mode: bool = True  # 测试模式开关，True=宽松模式，False=严格模式
    # Hard Fallback 阈值（测试模式 / 严格模式）
    ocr_confidence_threshold_hard: tuple = (30, 60)  # OCR置信度低于此值触发hard fallback
    sanction_match_threshold_hard: tuple = (99, 95)  # 制裁匹配高于此值触发hard fallback
    # Soft Fallback 阈值（测试模式 / 严格模式）
    ocr_confidence_threshold_soft: tuple = (40, 60)  # OCR置信度在此范围触发soft fallback
    similarity_threshold_soft_low: tuple = (50, 85)  # 相似度在此低范围触发soft fallback
    similarity_threshold_soft_high: tuple = (60, 99)  # 相似度在此高范围触发soft fallback
    confidence_threshold_soft_low: tuple = (40, 60)  # 置信度在此低范围触发soft fallback
    confidence_threshold_soft_high: tuple = (50, 95)  # 置信度在此高范围触发soft fallback


# Global settings instance
settings = Settings()
