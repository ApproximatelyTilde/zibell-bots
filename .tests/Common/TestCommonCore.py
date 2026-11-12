import base64                                  as Base64Library
import json                                    as JSONLibrary
import typing                                  as Typing
import unittest.mock                           as Mock
import hikari                                  as Hikari
import pytest                                  as Pytest
import Common.Configuration.BaseConfig         as BaseConfig
import Common.Services.PlatformClient          as PlatformClient
import Common.Services.ServerSettingsService   as ServerSettings
import Common.Services.EncounterManagerService as EncounterManager
import Common.Services.TargetResolverService   as TargetResolver
import Common.Decorators.AuthorizationDecorators as AuthorizationDecorators
import Common.Decorators.RateLimitDecorator    as RateLimitDecorator
import Common.Services.RateLimitService        as RateLimit
import Common.Application.Components.VersionView as VersionView
import Common.Application.Components.InitiativeControls as InitiativeControls
import Common.Application.Components.RollRequestView as RollRequestView

def TestBasePlatformClientTokenAndSheetURL() -> None:
    Client        : PlatformClient.BasePlatformClient = PlatformClient.BasePlatformClient(BaseURL = "http://localhost:8000/_Internal/", SecretKey = "Secret123", ServiceSubject = "Boffn")
    Token         : str                               = Client.GenerateServiceToken()
    Parts         : list[str]                         = Token.split(".")
    assert len(Parts) == 3
    PaddedPayload : str                               = Parts[1] + ("=" * ((4 - (len(Parts[1]) % 4)) % 4))
    DecodedPayload: dict[str, Typing.Any]             = JSONLibrary.loads(Base64Library.urlsafe_b64decode(PaddedPayload).decode("utf-8"))
    assert DecodedPayload["sub"] == "Boffn"
    assert DecodedPayload["token_type"] == "service"
    assert "role" not in DecodedPayload
    assert Client.BuildCharacterSheetURL("abc-123") == "http://localhost:8000/characters/abc-123"
    assert Client.BuildCharacterSheetURL("abc-123", CharacterRecord = {"WebURL": "https://app.zibell.test/characters/abc-123"}) == "https://app.zibell.test/characters/abc-123"

@Pytest.mark.asyncio
async def TestBasePlatformClientHealthAndScopedCalls() -> None:
    Client: PlatformClient.BasePlatformClient = PlatformClient.BasePlatformClient(BaseURL = "http://localhost:8000/_Internal/", SecretKey = "Secret123", ServiceSubject = "Beepr")
    MockResponse: Mock.MagicMock              = Mock.MagicMock(status_code = 200)
    MockResponse.json.return_value            = {"ID": "c1"}
    MockResponse.raise_for_status             = Mock.MagicMock()

    with Mock.patch.object(Client.HTTPClient, "get", new = Mock.AsyncMock(return_value = MockResponse)) as MockGet, Mock.patch.object(Client.HTTPClient, "delete", new = Mock.AsyncMock(return_value = MockResponse)) as MockDelete:
        assert await Client.CheckHealth() is True
        assert MockGet.call_args.args[0] == "Health"

        await Client.FetchCombatEncounter("chan-1", GameSystem = "MGT2E")
        assert MockGet.call_args.kwargs["params"] == {"GameSystem": "MGT2E"}

        await Client.FetchCharactersByDiscordID("42", GameSystem = "MGT2E")
        assert MockGet.call_args.kwargs["params"] == {"DiscordID": "42", "GameSystem": "MGT2E"}

        Found: Typing.Optional[dict[str, Typing.Any]] = await Client.FetchCharacterByID("c1")
        assert Found == {"ID": "c1"}
        assert MockGet.call_args.args[0] == "Characters/c1"

        await Client.DeleteCombatEncounter("chan-1", GameSystem = "MGT2E")
        assert MockDelete.call_args.kwargs["params"] == {"GameSystem": "MGT2E"}

    await Client.Close()

@Pytest.mark.asyncio
async def TestServerSettingsDefaultsAndSoftRole() -> None:
    MockPlatform: Mock.AsyncMock = Mock.AsyncMock()
    MockPlatform.FetchServerSettings.return_value = {"GuildID": "100", "MacroMasterRoleID": "555", "MacroMasterRoleName": "Table Admin"}
    MockPlatform.SaveServerSettings.return_value  = {"GuildID": "100", "MacroMasterRoleID": None, "MacroMasterRoleName": "Macro Master"}

    Service: ServerSettings.ServerSettingsService = ServerSettings.ServerSettingsService(PlatformClientInstance = MockPlatform)
    DMSettings: ServerSettings.ServerSettingsModel = await Service.GetServerSettings(None)
    assert DMSettings.MacroMasterRoleName == "Macro Master"
    assert not hasattr(DMSettings, "CommandPrefixDND5E")
    assert not hasattr(DMSettings, "RuleSetEnforcementMode")

    Loaded: ServerSettings.ServerSettingsModel = await Service.GetServerSettings(100)
    assert Loaded.MacroMasterRoleID == "555"
    assert Loaded.MacroMasterRoleName == "Table Admin"

    Reset: ServerSettings.ServerSettingsModel = await Service.ResetServerSettings(100)
    assert Reset.MacroMasterRoleID is None
    assert Reset.MacroMasterRoleName == "Macro Master"

def TestEncounterManagerHikariEmbed() -> None:
    Manager  : EncounterManager.EncounterManagerService = EncounterManager.EncounterManagerService(DefaultGameSystem = "DND5E", AccentColor = 0x0030A6)
    Encounter: EncounterManager.CombatEncounter         = Manager.CreateEncounter("chan-1", InitiativeMode = "Popcorn")
    Encounter.AddCombatant(EncounterManager.CombatantEntry(ID = "c1", Name = "Aria", Initiative = 15, CurrentHitPoints = 20, MaxHitPoints = 25, ArmorClass = 14))
    Encounter.AddCombatant(EncounterManager.CombatantEntry(ID = "c2", Name = "Goblin", Initiative = 12, CurrentHitPoints = 7, MaxHitPoints = 7, ArmorClass = 13))

    Embed: Hikari.Embed = Manager.FormatEncounterEmbed(Encounter)
    assert isinstance(Embed, Hikari.Embed)
    assert "Popcorn Initiative" in (Embed.title or "")
    assert "Aria" in Embed.fields[0].value
    assert "/init pass" in (Embed.footer.text if (Embed.footer is not None) else "")

@Pytest.mark.asyncio
async def TestTargetResolverSingleSystem() -> None:
    MockState: Mock.AsyncMock = Mock.AsyncMock()
    MockState.ResolveActiveCharacter.return_value = {"ID": "char-1", "Name": "Zephyr", "GameSystem": "MGT2E", "DetailData": {"Characteristics": {"Endurance": 9}}}
    Resolver: TargetResolver.TargetResolverService = TargetResolver.TargetResolverService(StateService = MockState, GameSystem = "MGT2E", SystemDisplayName = "Mongoose Traveller")

    IsValid, Record, Error = await Resolver.ValidateActiveCharacter("42", "chan-1")
    assert IsValid is True
    assert Record is not None
    assert Error is None

    MockState.ResolveActiveCharacter.return_value = {"ID": "char-2", "Name": "Elara", "GameSystem": "DND5E"}
    IsValid, Record, Error = await Resolver.ValidateActiveCharacter("42", "chan-1")
    assert IsValid is False
    assert Record is None
    assert "Mongoose Traveller" in (Error or "")

def TestAuthorizationHelpers() -> None:
    Member: Mock.MagicMock = Mock.MagicMock()
    Member.id          = 100
    Member.permissions = Hikari.Permissions.NONE
    Member.role_ids    = [999]

    Role: Mock.MagicMock = Mock.MagicMock()
    Role.name = "Macro Master"
    Cache: Mock.MagicMock = Mock.MagicMock()
    Cache.get_roles_view_for_guild.return_value = {999: Role}

    Guild: Mock.MagicMock = Mock.MagicMock()
    Guild.owner_id = 1

    assert AuthorizationDecorators.IsMemberMacroMasterOrAdmin(Member, Guild, Hikari.Snowflake(10), Cache) is True
    assert AuthorizationDecorators.IsMemberDungeonMasterOrMacroMaster(Member, Guild, Hikari.Snowflake(10), Cache) is True

    Role.name = "Player"
    assert AuthorizationDecorators.IsMemberMacroMasterOrAdmin(Member, Guild, Hikari.Snowflake(10), Cache) is False

def TestRateLimitCooldownEmbed() -> None:
    Embed: Hikari.Embed = RateLimitDecorator.BuildRateLimitCooldownEmbed(2.5, "Scripting", FooterLabel = "Boffn │ Rate Limiter")
    assert isinstance(Embed, Hikari.Embed)
    assert "2.5s" in (Embed.description or "")
    assert Embed.footer is not None
    assert Embed.footer.text == "Boffn │ Rate Limiter"

def TestMiruSharedViewsConstruct() -> None:
    Record: dict[str, Typing.Any] = {"name": "Fireball", "source": "XPHB", "Versions": [{"Source": "XPHB", "SourceDisplayName": "PHB 2024", "PublicationYear": 2024, "Data": {"name": "Fireball"}}, {"Source": "PHB", "SourceDisplayName": "PHB 2014", "PublicationYear": 2014, "Data": {"name": "Fireball"}}]}
    VerView: VersionView.VersionView = VersionView.VersionView(RecordData = Record, FormatterFunction = lambda Data: Hikari.Embed(title = Data["name"]), AuthorID = 1)
    assert len(VerView.children) == 2

    Manager: EncounterManager.EncounterManagerService = EncounterManager.EncounterManagerService()
    Manager.CreateEncounter("chan-9", InitiativeMode = "Standard")
    InitView: InitiativeControls.InitiativeControlsView = InitiativeControls.InitiativeControlsView(Manager, "chan-9")
    assert len(InitView.children) == 3

    Resolver: TargetResolver.TargetResolverService = TargetResolver.TargetResolverService(StateService = Mock.AsyncMock(), GameSystem = "DND5E", SystemDisplayName = "Dungeons & Dragons")
    ReqView : RollRequestView.RollRequestView      = RollRequestView.RollRequestView(TitleText = "Perception Check", ModifierDescription = "**Target DC:** 15", RequesterName = "DM", TargetResolverInstance = Resolver, RollSummaryCallback = lambda Obj: "**18**")
    assert isinstance(ReqView.BuildRequestEmbed(), Hikari.Embed)
    assert len(ReqView.children) == 1
