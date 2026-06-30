from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    whatsapp_token: str
    whatsapp_phone_number_id: str
    whatsapp_verify_token: str

    class Config:
        env_file = ("../.env", ".env")  # works whether run from backend/ or Hospital/


settings = Settings()
