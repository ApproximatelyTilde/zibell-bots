import typing                           as Typing
import urllib.parse                     as URLParse
import httpx2                           as HTTPClient
import Common.Services.DebugService     as Debug
import Common.Services.PlatformClient   as PlatformClient

class MGT2EPlatformClient(PlatformClient.BasePlatformClient):
    def __init__(self, BaseURL: str, SecretKey: str) -> None:
        super().__init__(BaseURL = BaseURL, SecretKey = SecretKey, ServiceSubject = "Beepr")

    async def FetchMGT2EEntityLookup(self, Category: str, EntityName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        RequestHeaders : dict[str, str]        = self.GetDefaultHeaders()
        EncodedName    : str                   = URLParse.quote(EntityName, safe = "")
        QueryParameters: dict[str, Typing.Any] = {"Source": Source} if (Source is not None) else {}
        ResponseResult : HTTPClient.Response   = await self.HTTPClient.get(f"Library/MGT2E/Lookup/{Category}/{EncodedName}", params = QueryParameters if QueryParameters else None, headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"MGT2E Library Lookup Miss: Category=\"{Category}\", Name=\"{EntityName}\", Source=\"{Source}\"")
            return None

        ResponseResult.raise_for_status()
        ResultRecord: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Fetched MGT2E Library Entry: Category=\"{Category}\", Name=\"{EntityName}\", Source=\"{Source}\"")
        return ResultRecord

    async def SearchMGT2ELookup(self, QueryText: str, Category: Typing.Optional[str] = None, Limit: int = 5) -> dict[str, Typing.Any]:
        RequestHeaders : dict[str, str]        = self.GetDefaultHeaders()
        QueryParameters: dict[str, Typing.Any] = {"Query": QueryText, "Limit": Limit}
        if (Category is not None):
            QueryParameters["Category"] = Category

        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Library/MGT2E/Lookup", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        ResultRecord: dict[str, Typing.Any] = ResponseResult.json()
        Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"Searched MGT2E Library: Query=\"{QueryText}\", Category=\"{Category}\", Categories={len(ResultRecord.get("Results", {}))}")
        return ResultRecord
