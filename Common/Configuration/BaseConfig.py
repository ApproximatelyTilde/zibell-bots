import typing            as Typing
import pydantic          as Pydantic
import pydantic_settings as PydanticSettings

class BotIdentity(Pydantic.BaseModel):
    Name       : str
    GameSystem : str
    AccentColor: int
    FooterLabel: str
    Presence   : str

class BaseBotSettings(PydanticSettings.BaseSettings):
    ENVIRONMENT      : str                 = Pydantic.Field(..., min_length = 1)
    SECRET_KEY       : str                 = Pydantic.Field(..., min_length = 1)
    LOG_LEVEL        : str                 = Pydantic.Field(..., min_length = 1)
    PLATFORM_API_URL : str                 = Pydantic.Field(..., min_length = 1)
    DISCORD_GUILD_ID : Typing.Optional[str] = None
    DISCORD_BOT_TOKEN: str                 = Pydantic.Field(..., min_length = 1)
    DISCORD_CLIENT_ID: str                 = Pydantic.Field(..., min_length = 1)
    model_config                           = PydanticSettings.SettingsConfigDict(env_file = ".env", env_file_encoding = "utf-8", extra = "ignore")

    def ResolveGuildID(self) -> Typing.Optional[int]:
        if (self.DISCORD_GUILD_ID is None) or (not self.DISCORD_GUILD_ID.strip()):
            return None

        return int(self.DISCORD_GUILD_ID.strip())
