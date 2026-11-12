import typing                         as Typing
import httpx2                         as HTTPClient
import Common.Services.DebugService   as Debug
import Common.Services.PlatformClient as PlatformClient

class DND5EPlatformClient(PlatformClient.BasePlatformClient):
    def __init__(self, BaseURL: str, SecretKey: str) -> None:
        super().__init__(BaseURL = BaseURL, SecretKey = SecretKey, ServiceSubject = "Boffn")

    async def FetchRulesDataStore(self) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/DataStore", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchClassRules(self) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/Classes", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchSpellcastingAbility(self, ClassName: str, SubclassName: Typing.Optional[str] = None) -> Typing.Optional[str]:
        RequestHeaders : dict[str, str] = self.GetDefaultHeaders()
        QueryParameters: dict[str, str] = {"ClassName": ClassName}
        if (SubclassName is not None):
            QueryParameters["SubclassName"] = SubclassName

        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/SpellcastingAbility", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json().get("SpellcastingAbility")

    async def FetchCantripsList(self) -> list[str]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/Cantrips", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchEquipmentData(self) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/EquipmentData", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchEntityRulesData(self, EndpointCategory: str, EntityName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        try:
            RequestHeaders    : dict[str, str]        = self.GetDefaultHeaders()
            NormalizedCategory: str                   = EndpointCategory.strip()
            EncodedName       : str                   = HTTPClient.URL(EntityName).raw_path.decode("utf-8")
            QueryParameters   : dict[str, Typing.Any] = dict(Source = Source) if (Source is not None) else dict()
            ResponseResult    : HTTPClient.Response   = await self.HTTPClient.get(f"Characters/Rules/{NormalizedCategory}/{EncodedName}", params = QueryParameters if QueryParameters else None, headers = RequestHeaders)
            if (ResponseResult.status_code == 200):
                return ResponseResult.json()

            return None

        except Exception as FetchException:
            Debug.LogMessage(Level = Debug.LogLevel.Debug, Message = f"{EndpointCategory} Query Failed: Name=\"{EntityName}\", Error=\"{str(FetchException)}\"")
            return None

    async def FetchSpellDetails(self, SpellName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Spells", SpellName, Source)

    async def FetchMonsterDetails(self, MonsterName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Monsters", MonsterName, Source)

    async def FetchItemDetails(self, ItemName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Items", ItemName, Source)

    async def FetchFeatDetails(self, FeatName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Feats", FeatName, Source)

    async def FetchOptionDetails(self, OptionName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Options", OptionName, Source)

    async def FetchRuleDetails(self, RuleName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Rules", RuleName, Source)

    async def FetchBackgroundDetails(self, BackgroundName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Backgrounds", BackgroundName, Source)

    async def FetchSpeciesDetails(self, SpeciesName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Species", SpeciesName, Source)

    async def FetchConditionDetails(self, ConditionName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Conditions", ConditionName, Source)

    async def FetchDeityDetails(self, DeityName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Deities", DeityName, Source)

    async def FetchVehicleDetails(self, VehicleName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Vehicles", VehicleName, Source)

    async def FetchClassDetails(self, ClassName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Classes", ClassName, Source)

    async def FetchSubclassDetails(self, SubclassName: str, Source: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        return await self.FetchEntityRulesData("Subclasses", SubclassName, Source)

    async def SearchCompendium(self, QueryText: str, Category: Typing.Optional[str] = None, Limit: int = 5) -> dict[str, Typing.Any]:
        try:
            RequestHeaders : dict[str, str]        = self.GetDefaultHeaders()
            QueryParameters: dict[str, Typing.Any] = {"Query": QueryText, "Limit": Limit}
            if (Category is not None):
                QueryParameters["Category"] = Category.strip()

            ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Characters/Rules/Library/Search", params = QueryParameters, headers = RequestHeaders)
            if (ResponseResult.status_code == 200):
                return ResponseResult.json()

            return {"Query": QueryText, "Results": {}}

        except Exception as SearchException:
            Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Compendium Search Failed: Query=\"{QueryText}\", Error=\"{str(SearchException)}\"")
            return {"Query": QueryText, "Results": {}}

    async def FetchCharacterActions(self, CharacterID: str) -> list[dict[str, Typing.Any]]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Characters/{CharacterID}/Actions", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def CreateCharacterAction(self, CharacterID: str, ActionPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Characters/{CharacterID}/Actions", json = ActionPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def UpdateCharacterAction(self, CharacterID: str, ActionID: str, UpdatePayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.patch(f"Characters/{CharacterID}/Actions/{ActionID}", json = UpdatePayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteCharacterAction(self, CharacterID: str, ActionID: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Characters/{CharacterID}/Actions/{ActionID}", headers = RequestHeaders)
        return (ResponseResult.status_code == 200)

    async def CreateOrUpdateCounter(self, CharacterID: str, CounterPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Characters/{CharacterID}/Counters", json = CounterPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def MutateCounter(self, CharacterID: str, CounterName: str, Delta: Typing.Optional[int] = None, Value: Typing.Optional[int] = None, Operation: Typing.Optional[str] = None) -> dict[str, Typing.Any]:
        RequestHeaders   : dict[str, str]        = self.GetDefaultHeaders()
        PayloadDictionary: dict[str, Typing.Any] = dict()
        if (Delta is not None):
            PayloadDictionary["Delta"] = Delta

        if (Value is not None):
            PayloadDictionary["Value"] = Value

        if (Operation is not None):
            PayloadDictionary["Operation"] = Operation

        ResponseResult: HTTPClient.Response = await self.HTTPClient.patch(f"Characters/{CharacterID}/Counters/{CounterName}", json = PayloadDictionary, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteCounter(self, CharacterID: str, CounterName: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Characters/{CharacterID}/Counters/{CounterName}", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return False

        ResponseResult.raise_for_status()
        return True

    async def SetCharacterVariables(self, CharacterID: str, VariablesPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Characters/{CharacterID}/Variables", json = VariablesPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def ValidateAutomationTree(self, AutomationList: list[dict[str, Typing.Any]]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post("Automations/Validate", json = dict(Automation = AutomationList), headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchSnippets(self, Scope: str, OwnerID: Typing.Optional[str] = None, ServerID: Typing.Optional[str] = None) -> list[dict[str, Typing.Any]]:
        RequestHeaders : dict[str, str]        = self.GetDefaultHeaders()
        QueryParameters: dict[str, Typing.Any] = {"Scope": Scope}
        if (OwnerID is not None):
            QueryParameters["OwnerID"] = OwnerID

        if (ServerID is not None):
            QueryParameters["ServerID"] = ServerID

        ResponseResult: HTTPClient.Response = await self.HTTPClient.get("Snippets", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def CreateSnippet(self, SnippetPayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post("Snippets", json = SnippetPayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def UpdateSnippet(self, SnippetID: str, UpdatePayload: dict[str, Typing.Any]) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.patch(f"Snippets/{SnippetID}", json = UpdatePayload, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteSnippet(self, SnippetID: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Snippets/{SnippetID}", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return bool(ResponseResult.json().get("IsSuccess", False))

    async def FetchUserVariables(self, UserID: str, Name: Typing.Optional[str] = None) -> dict[str, Typing.Any]:
        RequestHeaders : dict[str, str]                  = self.GetDefaultHeaders()
        QueryParameters: Typing.Optional[dict[str, str]] = {"Name": Name} if (Name is not None) else None
        ResponseResult : HTTPClient.Response             = await self.HTTPClient.get(f"Variables/User/{UserID}", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def SaveUserVariable(self, UserID: str, Name: str, Value: Typing.Any = None) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Variables/User/{UserID}", json = {"Name": Name, "Value": Value}, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteUserVariable(self, UserID: str, Name: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Variables/User/{UserID}/{Name}", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return False

        ResponseResult.raise_for_status()
        return True

    async def FetchServerVariables(self, GuildID: str, Name: Typing.Optional[str] = None) -> dict[str, Typing.Any]:
        RequestHeaders : dict[str, str]                  = self.GetDefaultHeaders()
        QueryParameters: Typing.Optional[dict[str, str]] = {"Name": Name} if (Name is not None) else None
        ResponseResult : HTTPClient.Response             = await self.HTTPClient.get(f"Variables/Server/{GuildID}", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def SaveServerVariable(self, GuildID: str, Name: str, Value: Typing.Any = None) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post(f"Variables/Server/{GuildID}", json = {"Name": Name, "Value": Value}, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteServerVariable(self, GuildID: str, Name: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Variables/Server/{GuildID}/{Name}", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return False

        ResponseResult.raise_for_status()
        return True

    async def ListGlobalVariables(self, OwnerID: Typing.Optional[str] = None) -> list[dict[str, Typing.Any]]:
        RequestHeaders : dict[str, str]                  = self.GetDefaultHeaders()
        QueryParameters: Typing.Optional[dict[str, str]] = {"OwnerID": OwnerID} if (OwnerID is not None) else None
        ResponseResult : HTTPClient.Response             = await self.HTTPClient.get("Variables/Global", params = QueryParameters, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def FetchGlobalVariable(self, GvarID: str) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.get(f"Variables/Global/{GvarID}", headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def CreateGlobalVariable(self, Content: str, Name: Typing.Optional[str] = None, OwnerID: Typing.Optional[str] = None, ID: Typing.Optional[str] = None) -> str:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.post("Variables/Global", json = {"Content": Content, "Name": Name, "OwnerID": OwnerID, "ID": ID}, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return str(ResponseResult.json().get("ID", ""))

    async def UpsertGlobalVariable(self, GvarID: str, Content: str, Name: Typing.Optional[str] = None, OwnerID: Typing.Optional[str] = None) -> dict[str, Typing.Any]:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.put(f"Variables/Global/{GvarID}", json = {"Content": Content, "Name": Name, "OwnerID": OwnerID}, headers = RequestHeaders)
        ResponseResult.raise_for_status()
        return ResponseResult.json()

    async def DeleteGlobalVariable(self, GvarID: str) -> bool:
        RequestHeaders: dict[str, str]      = self.GetDefaultHeaders()
        ResponseResult: HTTPClient.Response = await self.HTTPClient.delete(f"Variables/Global/{GvarID}", headers = RequestHeaders)
        if (ResponseResult.status_code == 404):
            return False

        ResponseResult.raise_for_status()
        return True
