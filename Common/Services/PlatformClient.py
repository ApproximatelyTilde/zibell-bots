import base64                       as Base64Library
import hashlib                      as HashLibrary
import hmac                         as HMACLibrary
import json                         as JSONLibrary
import time                         as TimeLibrary
import typing                       as Typing
import httpx2                       as HTTPClient
import Common.Services.DebugService as Debug

DEFAULT_TOKEN_EXPIRATION_SECONDS: int = 3600

def EncodeBase64URL(DataBytes: bytes) -> str:
    return Base64Library.urlsafe_b64encode(DataBytes).rstrip(b"=").decode("utf-8")

class BasePlatformClient:
    def __init__(self, BaseURL: str, SecretKey: str, ServiceSubject: str = "ZibellBot") -> None:
        self.BaseURL             : str                    = BaseURL.rstrip("/")
        self.SecretKey           : str                    = SecretKey
        self.ServiceSubject      : str                    = ServiceSubject
        self.HTTPClient          : HTTPClient.AsyncClient = HTTPClient.AsyncClient(base_url = f"{self.BaseURL}/", timeout = 10.0)
        self.CachedServiceToken  : Typing.Optional[str]   = None
        self.TokenExpirationEpoch: int                    = 0

    def BuildCharacterSheetURL(self, CharacterID: str, CharacterRecord: Typing.Optional[dict[str, Typing.Any]] = None) -> str:
        if (CharacterRecord is not None):
            ServerURL: Typing.Optional[str] = CharacterRecord.get("WebURL")
            if (ServerURL is not None) and str(ServerURL).strip():
                return str(ServerURL).strip()

        WebBaseURL: str = self.BaseURL
        if WebBaseURL.endswith("/_Internal"):
            WebBaseURL = WebBaseURL[:-len("/_Internal")]

        return f"{WebBaseURL}/characters/{CharacterID}"

    def GenerateServiceToken(self, Subject: Typing.Optional[str] = None) -> str:
        ResolvedSubject: str                   = Subject if (Subject is not None) else self.ServiceSubject
        CurrentEpoch   : int                   = int(TimeLibrary.time())
        ExpirationEpoch: int                   = CurrentEpoch + DEFAULT_TOKEN_EXPIRATION_SECONDS
        HeaderData     : dict[str, str]        = {
            "alg": "HS256",
            "typ": "JWT"
        }
        PayloadData    : dict[str, Typing.Any] = {
            "sub"       : ResolvedSubject,
            "token_type": "service",
            "in_guild"  : True,
            "iat"       : CurrentEpoch,
            "exp"       : ExpirationEpoch
        }
        EncodedHeader : str   = EncodeBase64URL(JSONLibrary.dumps(HeaderData, separators = (",", ":")).encode("utf-8"))
        EncodedPayload: str   = EncodeBase64URL(JSONLibrary.dumps(PayloadData, separators = (",", ":")).encode("utf-8"))
        SigningInput  : str   = f"{EncodedHeader}.{EncodedPayload}"
        HMACDigest    : bytes = HMACLibrary.new(self.SecretKey.encode("utf-8"), SigningInput.encode("utf-8"), HashLibrary.sha256).digest()
        EncodedSig    : str   = EncodeBase64URL(HMACDigest)
        GeneratedToken: str   = f"{SigningInput}.{EncodedSig}"
        self.CachedServiceToken   = GeneratedToken
        self.TokenExpirationEpoch = ExpirationEpoch
        return GeneratedToken

    def GetDefaultHeaders(self) -> dict[str, str]:
        CurrentEpoch: int = int(TimeLibrary.time())
        if (self.CachedServiceToken is None) or (CurrentEpoch >= (self.TokenExpirationEpoch - 60)):
            self.GenerateServiceToken()

        return {
            "Authorization": f"Bearer {self.CachedServiceToken}",
            "Accept"       : "application/json"
        }

    async def Close(self) -> None:
        await self.HTTPClient.aclose()

    async def CheckHealth(self) -> bool:
        try:
            RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
            ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Health", headers = RequestHeaders)
            IsSuccess     : bool                = (ResponseResult.status_code == 200)
            Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Platform Health Check: Status={ResponseResult.status_code}, Healthy={IsSuccess}")
            return IsSuccess

        except Exception as TransportError:
            Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Platform Health Check Failed: Error=\"{str(TransportError)}\"")
            return False

    async def FetchAllCharacters(self) -> list[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        CharactersList: list[dict[str, Typing.Any]] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched All Characters: Count={len(CharactersList)}")
        return CharactersList

    async def FetchCharacterByID(self, CharacterID: str) -> Typing.Optional[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Characters/{CharacterID}", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return None

        ResponseResult.raise_for_status()
        CharacterRecord: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched Character by ID: CharacterID=\"{CharacterID[:8]}…\"")
        return CharacterRecord

    async def FetchCharactersByDiscordID(self, DiscordID: str, GameSystem: Typing.Optional[str] = None, EntityType: Typing.Optional[str] = None) -> list[dict[str, Typing.Any]]:
        RequestHeaders  : dict[str, str]        = self.GetDefaultHeaders()
        TargetDiscordStr: str                   = str(DiscordID).strip()
        QueryParameters : dict[str, Typing.Any] = {"DiscordID": TargetDiscordStr}
        if (GameSystem is not None):
            QueryParameters["GameSystem"] = GameSystem

        if (EntityType is not None):
            QueryParameters["EntityType"] = EntityType

        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        MatchingList: list[dict[str, Typing.Any]] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Matched Characters for DiscordID=\"{TargetDiscordStr}\": Count={len(MatchingList)}")
        return MatchingList

    async def FetchServerSettings(self, GuildID: str) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Servers/{GuildID}/Settings", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched Server Settings from Platform: GuildID={GuildID}")
        return ResultDictionary

    async def SaveServerSettings(self, GuildID: str, SettingsPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.put(f"Servers/{GuildID}/Settings", json = SettingsPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Saved Server Settings on Platform: GuildID={GuildID}")
        return ResultDictionary

    async def FetchCombatEncounter(self, ChannelID: str, GameSystem: str) -> Typing.Optional[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Combat/Encounters/{ChannelID}", params = {"GameSystem": GameSystem}, headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return None

        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched Combat Encounter from Platform: ChannelID={ChannelID}, GameSystem={GameSystem}")
        return ResultDictionary

    async def SaveCombatEncounter(self, ChannelID: str, EncounterPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.put(f"Combat/Encounters/{ChannelID}", json = EncounterPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Saved Combat Encounter on Platform: ChannelID={ChannelID}")
        return ResultDictionary

    async def DeleteCombatEncounter(self, ChannelID: str, GameSystem: str) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Combat/Encounters/{ChannelID}", params = {"GameSystem": GameSystem}, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Deleted Combat Encounter on Platform: ChannelID={ChannelID}, GameSystem={GameSystem}")
        return ResultDictionary

    async def ImportCharacter(self, ImportURL: str, DiscordID: str) -> dict[str, Typing.Any]:
        RequestHeaders   : dict[str, str] = self.GetDefaultHeaders()
        PayloadDictionary: dict[str, str] = {
            "ImportURL": ImportURL,
            "DiscordID": DiscordID
        }
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post("Characters/Import", json = PayloadDictionary, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Imported Character on Platform: Name=\"{ResultDictionary.get("Name")}\", DiscordID={DiscordID}")
        return ResultDictionary

    async def FetchCharacterCompanions(self, CharacterID: str) -> list[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Characters/{CharacterID}/Companions", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return []

        ResponseResult.raise_for_status()
        CompanionsList: list[dict[str, Typing.Any]] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched Character Companions: CharacterID=\"{CharacterID[:8]}…\", Count={len(CompanionsList)}")
        return CompanionsList

    async def TransferCharacterEntity(self, CharacterID: str, PayloadDictionary: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Characters/{CharacterID}/Transfer", json = PayloadDictionary, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultDictionary: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Transferred Entity on Platform: CharacterID=\"{CharacterID[:8]}…\"")
        return ResultDictionary

    async def ResolvePlatformUserIDByDiscordID(self, DiscordID: str) -> Typing.Optional[str]:
        MatchedList: list[dict[str, Typing.Any]] = await self.FetchCharactersByDiscordID(str(DiscordID))
        for Record in MatchedList:
            OwnerDictionary: dict[str, Typing.Any] = Record.get("Owner", {})
            OwnerID        : Typing.Optional[str]  = OwnerDictionary.get("ID")
            if (OwnerID is not None) and str(OwnerID).strip():
                return str(OwnerID).strip()

            RecordOwnerID: Typing.Optional[str] = Record.get("OwnerID")
            if (RecordOwnerID is not None) and str(RecordOwnerID).strip():
                return str(RecordOwnerID).strip()

        return None

    async def PersistCharacterState(self, CharacterID: str, StatePatch: dict[str, Typing.Any]) -> Typing.Optional[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.patch(f"Characters/{CharacterID}/State", json = StatePatch, headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return None

        ResponseResult.raise_for_status()
        UpdatedRecord: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Persisted Character State on Platform: CharacterID=\"{CharacterID[:8]}…\"")
        return UpdatedRecord
