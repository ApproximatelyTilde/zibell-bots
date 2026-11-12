import time                           as TimeLibrary
import typing                         as Typing
import pydantic                       as Pydantic
import Common.Services.DebugService   as Debug
import Common.Services.PlatformClient as PlatformClient

DEFAULT_SETTINGS_TTL_SECONDS    : float = 300.0
DEFAULT_MACRO_MASTER_ROLE_NAME  : str   = "Macro Master"
DEFAULT_RULESET_ENFORCEMENT_MODE: str   = "Standard"

class ServerSettingsModel(Pydantic.BaseModel):
    GuildID            : str
    MacroMasterRoleID  : Typing.Optional[str] = None
    MacroMasterRoleName: str                  = DEFAULT_MACRO_MASTER_ROLE_NAME

class ServerSettingsService:
    def __init__(self, PlatformClientInstance: Typing.Optional[PlatformClient.BasePlatformClient] = None) -> None:
        self.PlatformClient         : Typing.Optional[PlatformClient.BasePlatformClient] = PlatformClientInstance
        self.SettingsCache          : dict[str, ServerSettingsModel]                     = dict()
        self.SettingsCacheTimestamps: dict[str, float]                                   = dict()

    async def GetServerSettings(self, GuildID: Typing.Optional[str | int]) -> ServerSettingsModel:
        if (GuildID is None):
            return ServerSettingsModel(GuildID = "DirectMessage")

        StringGuildID: str   = str(GuildID)
        CurrentTime  : float = TimeLibrary.monotonic()
        if (StringGuildID in self.SettingsCache):
            CachedTimestamp: float = self.SettingsCacheTimestamps.get(StringGuildID, CurrentTime)
            if ((CurrentTime - CachedTimestamp) < DEFAULT_SETTINGS_TTL_SECONDS):
                return self.SettingsCache[StringGuildID]

        if (self.PlatformClient is None):
            DefaultSettings: ServerSettingsModel = ServerSettingsModel(GuildID = StringGuildID)
            return DefaultSettings

        try:
            FetchedPayload: dict[str, Typing.Any] = await self.PlatformClient.FetchServerSettings(StringGuildID)
            RoleNameValue : str                   = str(FetchedPayload.get("MacroMasterRoleName") or DEFAULT_MACRO_MASTER_ROLE_NAME)
            SettingsRecord: ServerSettingsModel   = ServerSettingsModel(GuildID = str(FetchedPayload.get("GuildID", StringGuildID)), MacroMasterRoleID = FetchedPayload.get("MacroMasterRoleID"), MacroMasterRoleName = RoleNameValue)
            self.SettingsCache[StringGuildID]           = SettingsRecord
            self.SettingsCacheTimestamps[StringGuildID] = CurrentTime
            Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Loaded Server Settings into Cache: GuildID={StringGuildID}")
            return SettingsRecord

        except Exception as FetchError:
            Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to Fetch Server Settings for GuildID={StringGuildID}: {str(FetchError)}")
            if (StringGuildID in self.SettingsCache):
                return self.SettingsCache[StringGuildID]

            return ServerSettingsModel(GuildID = StringGuildID)

    async def UpdateServerSettings(self, GuildID: str | int, MacroMasterRoleID: Typing.Optional[str] = None, MacroMasterRoleName: Typing.Optional[str] = None) -> ServerSettingsModel:
        StringGuildID  : str                  = str(GuildID)
        CurrentSettings: ServerSettingsModel  = await self.GetServerSettings(StringGuildID)
        TargetRoleID   : Typing.Optional[str] = MacroMasterRoleID if (MacroMasterRoleID is not None) else CurrentSettings.MacroMasterRoleID
        TargetRoleName : str                  = MacroMasterRoleName if (MacroMasterRoleName is not None) else CurrentSettings.MacroMasterRoleName

        SavePayload: dict[str, Typing.Any] = {
            "MacroMasterRoleID"  : TargetRoleID,
            "MacroMasterRoleName": TargetRoleName
        }

        if (self.PlatformClient is None):
            UpdatedLocal: ServerSettingsModel = ServerSettingsModel(GuildID = StringGuildID, MacroMasterRoleID = TargetRoleID, MacroMasterRoleName = TargetRoleName)
            self.SettingsCache[StringGuildID]           = UpdatedLocal
            self.SettingsCacheTimestamps[StringGuildID] = TimeLibrary.monotonic()
            return UpdatedLocal

        SavedPayload: dict[str, Typing.Any] = await self.PlatformClient.SaveServerSettings(StringGuildID, SavePayload)
        UpdatedModel: ServerSettingsModel   = ServerSettingsModel(GuildID = str(SavedPayload.get("GuildID", StringGuildID)), MacroMasterRoleID = SavedPayload.get("MacroMasterRoleID", TargetRoleID), MacroMasterRoleName = str(SavedPayload.get("MacroMasterRoleName") or TargetRoleName))
        self.SettingsCache[StringGuildID]           = UpdatedModel
        self.SettingsCacheTimestamps[StringGuildID] = TimeLibrary.monotonic()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Updated Server Settings in Cache: GuildID={StringGuildID}")
        return UpdatedModel

    async def ResetServerSettings(self, GuildID: str | int) -> ServerSettingsModel:
        StringGuildID: str                 = str(GuildID)
        ResetPayload : dict[str, Typing.Any] = {
            "MacroMasterRoleID"  : None,
            "MacroMasterRoleName": DEFAULT_MACRO_MASTER_ROLE_NAME
        }

        if (self.PlatformClient is None):
            ResetLocal: ServerSettingsModel = ServerSettingsModel(GuildID = StringGuildID)
            self.SettingsCache[StringGuildID]           = ResetLocal
            self.SettingsCacheTimestamps[StringGuildID] = TimeLibrary.monotonic()
            return ResetLocal

        SavedPayload: dict[str, Typing.Any] = await self.PlatformClient.SaveServerSettings(StringGuildID, ResetPayload)
        UpdatedModel: ServerSettingsModel   = ServerSettingsModel(GuildID = str(SavedPayload.get("GuildID", StringGuildID)), MacroMasterRoleID = SavedPayload.get("MacroMasterRoleID"), MacroMasterRoleName = str(SavedPayload.get("MacroMasterRoleName") or DEFAULT_MACRO_MASTER_ROLE_NAME))
        self.SettingsCache[StringGuildID]           = UpdatedModel
        self.SettingsCacheTimestamps[StringGuildID] = TimeLibrary.monotonic()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Reset Server Settings in Cache: GuildID={StringGuildID}")
        return UpdatedModel

    def GetCachedMacroMasterRoleName(self, GuildID: Typing.Optional[str | int]) -> str:
        if (GuildID is None):
            return DEFAULT_MACRO_MASTER_ROLE_NAME

        StringGuildID: str = str(GuildID)
        if (StringGuildID in self.SettingsCache):
            return self.SettingsCache[StringGuildID].MacroMasterRoleName

        return DEFAULT_MACRO_MASTER_ROLE_NAME
