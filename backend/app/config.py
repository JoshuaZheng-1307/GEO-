"""全局配置：数据库、Redis、采集与分析参数。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # 基础设施
    DATABASE_URL: str = "postgresql+psycopg2://geo:geo123@localhost:5432/geo_monitor"
    REDIS_URL: str = "redis://localhost:6379/0"

    # 采集
    CRAWL_TIMEOUT_MS: int = 30000
    NAV_TIMEOUT_MS: int = 20000
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
    HEADLESS: bool = True

    # 分析基准（对齐 SheepGEO 模板的行业平均 65 分）
    INDUSTRY_BENCHMARK: int = 65
    CONTENT_TARGET_CHARS: int = 1500  # 模板建议产品页 1500-2000 字符

    # 竞品对比：抓取缓存 TTL（秒）与单次对比扣费
    COMPETITOR_CACHE_TTL: int = 6 * 3600
    COMPETITOR_COST: int = 15

    # AI 自动发现竞品：检索 + TOP5 量化对比 + 优势/不足分析
    AUTO_COMPETITOR_COST: int = 25
    AUTO_COMPETITOR_LIMIT: int = 5
    SEARCH_CACHE_TTL: int = 6 * 3600

    # SEO 附加体检（可选模块）：单次扣费
    SEO_COST: int = 5

    # 多生成式引擎模拟（可扩展为真实 API）
    SIMULATED_ENGINES: list = [
        "BaiduAI", "Perplexity", "ChatGLM", "Kimi", "Tongyi",
    ]

    class Config:
        env_file = ".env"
        env_prefix = "GEO_"


settings = Settings()
