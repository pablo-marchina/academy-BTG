from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Groq / LLM
    GROQ_API_KEY: str = ""

    # Anthropic
    ANTHROPIC_API_KEY: str = ""

    # ANBIMA
    ANBIMA_API_KEY: str = ""
    ANBIMA_CLIENT_ID: str = ""
    ANBIMA_CLIENT_SECRET: str = ""
    ANBIMA_ACCESS_TOKEN: str = ""

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Slack
    SLACK_BOT_TOKEN: str = ""

    # WhatsApp
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""
    WHATSAPP_WEBHOOK_VERIFY_TOKEN: str = ""

    # Pipeline
    SCORE_THRESHOLD: float = 65.0
    DATE_LOOKBACK_DAYS: int = 30
    COLETA_INTERVALO_MINUTOS: int = 360
    COLETA_MAX_AGE_HOURS: int = 6
    COLETA_STARTUP_CATCHUP: bool = True

    # HTTP client
    REQUEST_TIMEOUT: int = 60
    HTTP_MAX_RETRIES: int = 3
    HTTP_BACKOFF_BASE: float = 2.0
    BCB_TIMEOUT: int = 15
    CVM_TIMEOUT: int = 60
    CNPJ_TIMEOUT: float = 20.0
    ANBIMA_TIMEOUT: int = 30
    ANBIMA_TOKEN_TIMEOUT: int = 15
    FUNDAMENTUS_TIMEOUT: float = 20.0
    CNPJ_MAX_RETRIES: int = 3
    CNPJ_BACKOFF_BASE: float = 5.0
    CNPJ_INTER_REQUEST_DELAY: float = 0.3

    # Storage
    SQLITE_PATH: str = "data/btg_intelligence.db"
    QDRANT_PATH: str = "data/qdrant"
    PDF_STORAGE_PATH: str = "data/pdfs"
    FII_INDICADORES_PATH: str = ""

    # Webhook
    WEBHOOK_URL: str = ""

    # API / frontend local
    ENV: str = "development"
    API_AUTH_DISABLED: bool = False
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # URLs base
    ANBIMA_BASE_URL: str = "https://api.anbima.com.br"
    CVM_BASE_URL: str = "https://dados.cvm.gov.br"
    BCB_BASE_URL: str = "https://api.bcb.gov.br"
    BCB_OLINDA_URL: str = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"
    BRASILAPI_BASE_URL: str = "https://brasilapi.com.br/api"
    B3_FUNDS_LISTED_URL: str = "https://sistemaswebb3-listados.b3.com.br/fundsListedPage/FII"
    FUNDAMENTUS_BASE_URL: str = "https://www.fundamentus.com.br"

    # CVM paths
    CVM_OFERTA_DISTRIB_PATH: str = "/dados/oferta/DISTRIB/DADOS/oferta_distribuicao.zip"
    CVM_CKAN_API_URL: str = "https://dados.cvm.gov.br/api/3/action/package_show"
    CVM_FII_INF_MENSAL_DATASET: str = "fii-doc-inf_mensal"
    CVM_FIE_MEDIDAS_DATASET: str = "fie-medidas"
    CVM_ADM_FII_CAD_DATASET: str = "adm_fii-cad"

    # BCB series codes
    BCB_LOOKBACK_DAYS: int = 365
    BCB_FOCUS_TOP: int = 6

    # BCB SGS series codes
    SGS_SELIC_META: int = 432
    SGS_DI_OVERNIGHT: int = 12
    SGS_IPCA_MENSAL: int = 433
    SGS_PTAX_DOLAR: int = 1
    SGS_IGPM_MENSAL: int = 189
    SGS_INPC_MENSAL: int = 188
    SGS_IGP_DI_MENSAL: int = 190
    SGS_IPC_FIPE: int = 191
    SGS_SELIC_ACUM_12M: int = 4390
    SGS_PRODUCAO_INDUSTRIAL: int = 21859
    SGS_TAXA_DESEMPREGO: int = 24369
    SGS_DIVIDA_LIQUIDA_SGP: int = 4534
    SGS_RESULTADO_PRIMARIO: int = 5796
    SGS_CONTROLE_CREDITO: int = 20626

    # Curva DI interpolation: list of (month_index, fraction) pairs
    CURVA_DI_PAIRS: list[tuple[int, float]] = [
        (1, 0), (3, 0), (6, 0.1), (12, 0.3),
        (24, 0.6), (36, 1), (60, 1), (120, 1),
    ]

    # Regime detection
    REGIME_ABERTURA_THRESHOLD: float = 0.25
    REGIME_FECHAMENTO_THRESHOLD: float = -0.25
    REGIME_MIN_POINTS: int = 3

    # ANBIMA
    ANBIMA_PRODUCT_TYPES: list[str] = ["Debentures", "CRI", "CRA", "FII", "FIP"]
    ANBIMA_TOKEN_EXPIRY_BUFFER: int = 60
    ANBIMA_TOKEN_DEFAULT_EXPIRY: int = 3600
    ANBIMA_OAUTH_URL: str = "/oauth/access-token"

    # CVM DFP paths
    CVM_DFP_PATH: str = "/dados/CIA_ABERTA/DOC/DFP/DADOS"
    CVM_ITR_PATH: str = "/dados/CIA_ABERTA/DOC/ITR/DADOS"
    CVM_DFP_YEARS_BACK: int = 3

    # Yahoo Finance
    YF_TICKER_PATTERN: str = r"^[A-Z]{4}11$"
    YF_BR_SUFFIX: str = ".SA"
    YF_DEFAULT_HISTORY_PERIOD: str = "1y"

    # CNPJ API
    CNPJ_API_TIMEOUT: float = 20.0
    CNPJ_API_MAX_RETRIES: int = 3
    CNPJ_API_BACKOFF_BASE: float = 5.0
    CNPJ_API_INTER_REQUEST_DELAY: float = 0.3

    # FII collected
    FII_RESOURCE_FORMATS: set[str] = {"CSV", "ZIP"}
    FUNDAMENTUS_DETAIL_PATH: str = "/detalhes.php"
    FUNDAMENTUS_RESULTADO_PATH: str = "/fii_resultado.php"

    # Enriquecimento
    FII_EMISSOR_TICKER_MAP_PATH: str = "data/fii_emissor_ticker_map.json"
    FII_NAME_TICKER_MAP_PATH: str = "data/fii_name_ticker_map.json"

    # Analytics
    MAX_PDF_EXTRACTIONS: int = 250
    MAX_DOCS_PERSIST: int = 2000
    PDF_PAGE_SCAN_LIMIT: int = 0
    PDF_SELECTED_PAGE_LIMIT: int = 30
    PDF_SELECTED_TEXT_MAX_CHARS: int = 45000
    ALLOW_FUZZY_NAME_MATCH: bool = False
    COMPLEMENTOS_CRITICAL_FIELDS: set[str] = {"taxa_raw", "ticker", "rating", "vencimento", "volume_mm", "isin"}
    COMPLEMENTOS_FII_PRODUTOS: set[str] = {"fii", "cotas_de_fii", "fiagro", "cotas_de_fiagro", "fundo imobiliario"}
    COMPLEMENTOS_PEER_LIMIT: int = 5
    COMPLEMENTOS_SEARCH_TERM_LIMIT: int = 4
    COMPLEMENTOS_CONFIDENCE_CONECTADO_FLEXIVEL: float = 0.72
    COMPLEMENTOS_CONFIDENCE_CRITICAL: float = 0.8
    COMPLEMENTOS_CONFIDENCE_INFERIDO: float = 0.35
    COMPLEMENTOS_CONFIDENCE_NAO_APLICAVEL: float = 1.0
    COMPLEMENTOS_CONFIDENCE_INDISPONIVEL: float = 0.0
    COMPLEMENTOS_MIN_OCCURRENCE_CRITICAL: int = 2
    COMPLEMENTOS_SCORE_HIGH: int = 70
    COMPLEMENTOS_SCORE_MEDIUM: int = 45

    # DB engine
    DB_ECHO: bool = False
    DB_POOL_PRE_PING: bool = True

    @property
    def anbima_token_ativo(self) -> str:
        return self.ANBIMA_ACCESS_TOKEN or self.ANBIMA_API_KEY or ""

    @property
    def anbima_configurada(self) -> bool:
        return bool(
            self.ANBIMA_ACCESS_TOKEN
            or self.ANBIMA_API_KEY
            or self.ANBIMA_CLIENT_ID
        )

    @property
    def cvm_oferta_distrib_url(self) -> str:
        return f"{self.CVM_BASE_URL}{self.CVM_OFERTA_DISTRIB_PATH}"

    @property
    def cvm_dfp_base_url(self) -> str:
        return f"{self.CVM_BASE_URL}{self.CVM_DFP_PATH}"

    @property
    def cvm_itr_base_url(self) -> str:
        return f"{self.CVM_BASE_URL}{self.CVM_ITR_PATH}"

    @property
    def brasilapi_cnpj_url(self) -> str:
        return f"{self.BRASILAPI_BASE_URL}/cnpj/v1/{{cnpj}}"

    @property
    def b3_fii_list_url(self) -> str:
        return self.B3_FUNDS_LISTED_URL

    @property
    def fundamentus_resultado_url(self) -> str:
        return f"{self.FUNDAMENTUS_BASE_URL}{self.FUNDAMENTUS_RESULTADO_PATH}"

    @property
    def fundamentus_detalhes_url(self) -> str:
        return f"{self.FUNDAMENTUS_BASE_URL}{self.FUNDAMENTUS_DETAIL_PATH}"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    LOG_FILE: str = "logs/btg_intelligence.log"
    LOG_LEVEL: str = "INFO"

    @property
    def sgs_series(self) -> dict[str, int]:
        return {
            "selic_meta": self.SGS_SELIC_META,
            "di_overnight": self.SGS_DI_OVERNIGHT,
            "ipca_mensal": self.SGS_IPCA_MENSAL,
            "ptax_dolar": self.SGS_PTAX_DOLAR,
            "igpm_mensal": self.SGS_IGPM_MENSAL,
            "inpc_mensal": self.SGS_INPC_MENSAL,
            "igp_di_mensal": self.SGS_IGP_DI_MENSAL,
            "ipc_fipe": self.SGS_IPC_FIPE,
            "selic_acumulada_12m": self.SGS_SELIC_ACUM_12M,
            "producao_industrial": self.SGS_PRODUCAO_INDUSTRIAL,
            "taxa_desemprego": self.SGS_TAXA_DESEMPREGO,
            "divida_liquida_sgp": self.SGS_DIVIDA_LIQUIDA_SGP,
            "resultado_primario": self.SGS_RESULTADO_PRIMARIO,
            "controle_credito": self.SGS_CONTROLE_CREDITO,
        }

    def setup_dirs(self) -> None:
        for p in [self.PDF_STORAGE_PATH, self.QDRANT_PATH, Path(self.LOG_FILE).parent]:
            Path(p).mkdir(parents=True, exist_ok=True)
        Path(self.SQLITE_PATH).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
