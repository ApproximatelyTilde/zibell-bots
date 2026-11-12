import importlib                            as ImportLib
import unittest.mock                        as Mock
import hikari                               as Hikari
import pytest                               as Pytest
import Boffn.Main                           as BoffnMain
import Boffn.Services.DND5EPlatformClient   as DND5EPlatform
import Boffn.Services.CharacterStateService as CharacterState
import Boffn.Application.Commands.DiceCommands as BoffnDiceCommands
import Boffn.Application.Commands.CheckCommands as BoffnCheckCommands
import Boffn.Application.Commands.CharacterCommands as BoffnCharacterCommands
import Boffn.Application.Commands.InitiativeCommands as BoffnInitCommands
import Boffn.Application.Commands.AliasingCommands as BoffnAliasingCommands
import Boffn.Application.Components.DND5ERollView as DND5ERollView
import Common.Application.Commands.SystemCommands as SystemCommands
import Common.Services.DiceService          as Dice
import Common.Services.EncounterManagerService as EncounterManager

def TestBoffnCommandTreeAndLimits() -> None:
    ImportLib.reload(SystemCommands)
    ImportLib.reload(BoffnCharacterCommands)
    Runtime = BoffnMain.BuildBoffnRuntime()
    Commands: dict = {}
    for CmdDict in Runtime.ArcClient._commands.values():
        for Cmd in CmdDict.values():
            Commands[Cmd.name] = Cmd

    assert len(Commands) == 23
    assert "alias" not in Commands
    assert "other" not in Commands
    assert set(Commands["character"].children.keys()) == {"select", "sheet", "list", "delete", "status", "inventory", "currency"}
    assert set(Commands["settings"].children.keys()) == {"server", "character"}
    assert set(Commands["init"].children["effect"].children.keys()) == {"add", "remove", "condition"}
    assert set(Commands["init"].children["options"].children.keys()) == {"combatant", "encounter"}
    assert "pass" in Commands["init"].children
    assert set(Commands["init"].children["add"].children.keys()) == {"monster", "companion"}
    assert set(Commands["snippet"].children["server"].children.keys()) == {"set", "list", "delete", "export", "import"}
    assert len(Commands["lookup"].children) == 14

@Pytest.mark.asyncio
async def TestBoffnRollCountAndCommentSeparation() -> None:
    Context: Mock.AsyncMock = Mock.AsyncMock()
    Context.author.username = "Alice"
    await BoffnDiceCommands.RollCommand.callback(Context, Formula = "1d6+2", Count = 3, Advantage = "Normal", Comment = "Fire damage 99d99", DiceRoller = Dice.DiceRollerService())
    SentEmbed = Context.respond.call_args.kwargs["embed"]
    assert "Fire damage 99d99" in (SentEmbed.title or "")
    assert "Total:" in (SentEmbed.description or "")

@Pytest.mark.asyncio
async def TestBoffnInitEffectConditionAndOptionsMaxHP() -> None:
    Encounters: EncounterManager.EncounterManagerService = EncounterManager.EncounterManagerService(DefaultGameSystem = "DND5E")
    Encounter : EncounterManager.CombatEncounter         = Encounters.CreateEncounter("chan-7", InitiativeMode = "Standard")
    Encounter.AddCombatant(EncounterManager.CombatantEntry(ID = "c1", Name = "Goblin", Initiative = 10, CurrentHitPoints = 15, MaxHitPoints = 15, ArmorClass = 13))

    Context: Mock.AsyncMock = Mock.AsyncMock()
    Context.channel_id = "chan-7"

    await BoffnInitCommands.EffectConditionCommand.callback(Context, Name = "poisoned", Target = "Goblin", Encounters = Encounters)
    assert "Poisoned" in Encounter.Combatants[0].Conditions

    await BoffnInitCommands.OptionCombatantCommand.callback(Context, Name = "Goblin", MaxHP = 8, AC = None, Note = None, Hidden = None, Encounters = Encounters)
    assert Encounter.Combatants[0].MaxHitPoints == 8
    assert Encounter.Combatants[0].CurrentHitPoints == 8

@Pytest.mark.asyncio
async def TestBoffnCharacterSheetIncludesPlatformLink() -> None:
    Platform    : DND5EPlatform.DND5EPlatformClient    = DND5EPlatform.DND5EPlatformClient(BaseURL = "http://localhost:8000/_Internal/", SecretKey = "Secret")
    StateService: CharacterState.CharacterStateService = CharacterState.CharacterStateService(PlatformClientInstance = Platform)
    Record      : dict                                 = {"ID": "hero-42", "Name": "Lyra", "GameSystem": "DND5E", "DetailData": {"TotalLevel": 3, "HitPoints": {"CurrentHitPoints": 22, "MaxHitPoints": 22}, "ArmorClass": {"TotalArmorClass": 15}}}
    Resolver    : Mock.AsyncMock                       = Mock.AsyncMock()
    Resolver.ValidateActiveCharacter.return_value      = (True, Record, None)
    Context     : Mock.AsyncMock                       = Mock.AsyncMock()
    Context.author.id  = 1
    Context.channel_id = 2

    await BoffnCharacterCommands.SheetCharacter.callback(Context, Platform = Platform, StateService = StateService, Resolver = Resolver)
    SentEmbed = Context.respond.call_args.kwargs["embed"]
    assert SentEmbed.url == "http://localhost:8000/characters/hero-42"
    assert len(Context.respond.call_args.kwargs["components"]) == 1

def TestDND5ERollViewConstructs() -> None:
    StateService: CharacterState.CharacterStateService = CharacterState.CharacterStateService()
    Record      : dict                                 = {"ID": "h1", "Name": "Lyra", "DetailData": {"ProficiencyBonus": 2, "AbilityScores": {"Dexterity": {"TotalScore": 16, "Modifier": 3}}}}
    ViewInstance: DND5ERollView.DND5ERollView          = DND5ERollView.DND5ERollView(StateService = StateService, CharacterRecord = Record, InvokerDiscordID = 123)
    assert len(ViewInstance.children) == 4

@Pytest.mark.asyncio
async def TestBoffnSyncedVariableAndCounterContracts() -> None:
    Platform: Mock.AsyncMock = Mock.AsyncMock()
    Platform.FetchUserVariables.return_value   = {"UserID": "1", "Variables": {"foo": "bar"}}
    Platform.FetchServerVariables.return_value = {"GuildID": "2", "Variables": {"tax": "10"}}
    Platform.ListGlobalVariables.return_value  = [{"ID": "g1", "Name": "Table"}]
    Platform.DeleteGlobalVariable.return_value = True
    Platform.MutateCounter.return_value        = {"Counter": {"Value": 4}}
    Platform.DeleteCounter.return_value        = True

    Context: Mock.AsyncMock = Mock.AsyncMock()
    Context.author.id  = 1
    Context.guild_id   = 2
    Context.channel_id = 3

    await BoffnAliasingCommands.SetSnippet.callback(Context, Name = "Bless", Content = "1d4", Platform = Platform)
    Platform.CreateSnippet.assert_awaited_once_with({"Scope": "User", "OwnerID": "1", "Name": "bless", "Content": "1d4"})

    await BoffnAliasingCommands.ListUserVars.callback(Context, Platform = Platform)
    assert "foo" in (Context.respond.call_args.kwargs["embed"].description or "")

    await BoffnAliasingCommands.DeleteUserVar.callback(Context, Name = "foo", Platform = Platform)
    Platform.DeleteUserVariable.assert_awaited_once_with("1", "foo")

    await BoffnAliasingCommands.SetGlobalVar.callback(Context, Content = "data", Name = "Tbl", VarID = "g1", Platform = Platform)
    Platform.UpsertGlobalVariable.assert_awaited_once_with(GvarID = "g1", Content = "data", Name = "Tbl", OwnerID = "1")

    await BoffnAliasingCommands.DeleteGlobalVar.callback(Context, VarID = "g1", Platform = Platform)
    Platform.DeleteGlobalVariable.assert_awaited_once_with("g1")

    Record  : dict           = {"ID": "hero-1", "Name": "Lyra", "GameSystem": "DND5E", "DetailData": {"CustomCounters": {"Ki": {"Value": 3, "MaxValue": 5}}}}
    Resolver: Mock.AsyncMock = Mock.AsyncMock()
    Resolver.ValidateActiveCharacter.return_value = (True, Record, None)

    await BoffnAliasingCommands.SetCharVar.callback(Context, Name = "ammo", Value = "20", Platform = Platform, Resolver = Resolver)
    Platform.SetCharacterVariables.assert_awaited_once_with("hero-1", {"Name": "ammo", "Value": "20"})

    await BoffnAliasingCommands.CreateCounter.callback(Context, Name = "Ki", Maximum = 5, Minimum = 0, Platform = Platform, Resolver = Resolver)
    Platform.CreateOrUpdateCounter.assert_awaited_once_with("hero-1", {"Name": "Ki", "MinValue": 0, "MaxValue": 5, "Value": 5})

    await BoffnAliasingCommands.DisplayCounter.callback(Context, Name = "Ki", Resolver = Resolver)
    assert "3/5" in Context.respond.call_args.args[0]

    await BoffnAliasingCommands.EditCounter.callback(Context, Name = "Ki", Delta = 1, Value = None, Platform = Platform, Resolver = Resolver)
    assert "4" in Context.respond.call_args.args[0]

    await BoffnAliasingCommands.DeleteCounter.callback(Context, Name = "Ki", Platform = Platform, Resolver = Resolver)
    Platform.DeleteCounter.assert_awaited_once_with("hero-1", "Ki")
