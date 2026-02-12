"""Application configuration from environment."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Redis (session / fast state)
    redis_url: str = "redis://localhost:6379/0"

    # MongoDB (long-term storage)
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "intent_db"
    # Dialogue config (intents, slots, patterns) - Dialogflow CX style
    dialogue_config_collection: str = "dialogue_config"
    # Integration adapters (generic, loaded from DB)
    adapters_collection: str = "adapters"

    # NLP service (optional separate microservice)
    nlp_service_url: str = "http://localhost:8001"
    # Intent ML model (scikit-learn pipeline saved with joblib)
    intent_model_path: str = "models/intent_clf.joblib"
    intent_use_ml: bool = False  # set True to use ML model when available (fallback after rules)


settings = Settings()
