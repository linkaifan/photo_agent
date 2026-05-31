"""全局配置：基于 pydantic-settings 加载 .env 与默认值。"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """运行期配置；所有字段都可通过环境变量覆盖。"""

    model_config = SettingsConfigDict(
        env_prefix="PHOTO_AGENT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # VLM
    vlm_base_url: str = "http://29.163.128.228:10081/v1"
    vlm_api_key: str = "EMPTY"
    vlm_model: str = ""  # 空则启动时探测
    vlm_timeout: int = 30
    vlm_max_retries: int = Field(default=2, ge=0, le=5)  # JSON 解析/校验失败时的重试次数

    # 运行
    max_heal_iterations: int = Field(default=3, ge=0, le=10)
    output_dir: Path = Path("output")
    log_level: str = "INFO"

    # 内部路径（基于本文件定位项目根，避免依赖 cwd）
    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def styles_dir(self) -> Path:
        return self.project_root / "config" / "styles"

    @property
    def luts_dir(self) -> Path:
        return self.project_root / "assets" / "luts"


_settings: Settings | None = None


def get_settings() -> Settings:
    """单例式获取配置（避免重复读 .env）。"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
