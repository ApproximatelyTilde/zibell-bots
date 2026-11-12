import pydantic_settings                as PydanticSettings
import Common.Configuration.BaseConfig  as BaseConfig

BEEPR_IDENTITY: BaseConfig.BotIdentity = BaseConfig.BotIdentity(Name = "Beepr", GameSystem = "MGT2E", AccentColor = 0x005E5E, FooterLabel = "Beepr │ Mongoose Traveller", Presence = "/roll (Mongoose Traveller)")

class BeeprSettings(BaseConfig.BaseBotSettings):
    model_config = PydanticSettings.SettingsConfigDict(env_file = (".env", "Beepr/.env"), env_file_encoding = "utf-8", extra = "ignore")

def LoadSettings() -> BeeprSettings:
    return BeeprSettings()
