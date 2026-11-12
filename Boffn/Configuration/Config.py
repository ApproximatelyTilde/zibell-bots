import pydantic_settings               as PydanticSettings
import Common.Configuration.BaseConfig as BaseConfig

BOFFN_IDENTITY: BaseConfig.BotIdentity = BaseConfig.BotIdentity(Name = "Boffn", GameSystem = "DND5E", AccentColor = 0x0030A6, FooterLabel = "Boffn │ Dungeons & Dragons", Presence = "/roll (Dungeons & Dragons)")

class BoffnSettings(BaseConfig.BaseBotSettings):
    model_config = PydanticSettings.SettingsConfigDict(env_file = (".env", "Boffn/.env"), env_file_encoding = "utf-8", extra = "ignore")

def LoadSettings() -> BoffnSettings:
    return BoffnSettings()
