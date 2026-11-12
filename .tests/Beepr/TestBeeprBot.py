import importlib                            as ImportLib
import unittest.mock                        as Mock
import hikari                               as Hikari
import pytest                               as Pytest
import Beepr.Main                           as BeeprMain
import Beepr.Services.MGT2EPlatformClient   as MGT2EPlatform
import Beepr.Services.MGT2EStateService     as MGT2EState
import Beepr.Application.Commands.DiceCommands as BeeprDiceCommands
import Beepr.Application.Commands.CombatCommands as BeeprCombatCommands
import Beepr.Application.Commands.CharacterCommands as BeeprCharacterCommands
import Beepr.Application.Components.MGT2ERollView as MGT2ERollView
import Common.Services.EncounterManagerService as EncounterManager
import Common.Services.TargetResolverService as TargetResolver
import Common.Services.DiceService          as Dice

def TestBeeprCommandTreeAndLimits() -> None:
    Runtime = BeeprMain.BuildBeeprRuntime()
    Commands: dict = {}
    for CmdDict in Runtime.ArcClient._commands.values():
        for Cmd in CmdDict.values():
            Commands[Cmd.name] = Cmd

    assert len(Commands) == 12
    assert set(Commands["character"].children.keys()) == {"select", "list", "delete", "sheet", "status", "inventory", "currency"}
    assert set(Commands["companion"].children.keys()) == {"select", "list", "sheet", "transfer"}
    assert set(Commands["lookup"].children.keys()) == {"all", "item", "career", "skill", "spacecraft", "vehicle", "robot", "species", "psionic", "bestiary", "table", "world", "rule"}
    assert "add" in Commands["init"].children
    assert set(Commands["init"].children["add"].children.keys()) == {"monster", "companion"}
    assert "condition" in Commands["init"].children
    assert "other" not in Commands
    assert "heal" not in Commands

@Pytest.mark.asyncio
async def TestBeeprRollRejectsBothBoonAndBane() -> None:
    Context: Mock.AsyncMock = Mock.AsyncMock()
    await BeeprDiceCommands.RollCommand.callback(Context, Formula = "2d6", Difficulty = 8, Modifier = 0, Boon = True, Bane = True, Comment = None, StateService = MGT2EState.MGT2EStateService(), DiceRoller = Dice.DiceRollerService())
    Context.respond.assert_awaited_once()
    CallKwargs = Context.respond.call_args.kwargs
    assert CallKwargs.get("flags") == Hikari.MessageFlag.EPHEMERAL

@Pytest.mark.asyncio
async def TestBeeprDamageIgnoreArmorAndNegativeHeal() -> None:
    StateService: MGT2EState.MGT2EStateService = MGT2EState.MGT2EStateService()
    Record      : dict                         = {"ID": "t1", "Name": "Jax", "GameSystem": "MGT2E", "DetailData": {"Characteristics": {"Endurance": 6, "Strength": 7, "Dexterity": 7}, "MaxCharacteristics": {"Endurance": 8, "Strength": 7, "Dexterity": 7}, "Armor": {"Protection": 4}}}
    Resolver    : Mock.AsyncMock               = Mock.AsyncMock()
    Resolver.ValidateActiveCharacter.return_value = (True, Record, None)
    Encounters  : EncounterManager.EncounterManagerService = EncounterManager.EncounterManagerService(DefaultGameSystem = "MGT2E")
    Context     : Mock.AsyncMock               = Mock.AsyncMock()
    Context.author.id  = 1
    Context.channel_id = 10

    await BeeprCombatCommands.DamageCommand.callback(Context, Amount = 5, Attribute = None, Target = None, IgnoreArmor = True, StateService = StateService, Resolver = Resolver, Encounters = Encounters)
    assert Record["DetailData"]["Characteristics"]["Endurance"] == 1

    await BeeprCombatCommands.DamageCommand.callback(Context, Amount = -3, Attribute = None, Target = None, IgnoreArmor = False, StateService = StateService, Resolver = Resolver, Encounters = Encounters)
    assert Record["DetailData"]["Characteristics"]["Endurance"] == 4

@Pytest.mark.asyncio
async def TestBeeprCharacterSheetIncludesPlatformLink() -> None:
    Platform    : MGT2EPlatform.MGT2EPlatformClient = MGT2EPlatform.MGT2EPlatformClient(BaseURL = "http://localhost:8000/_Internal/", SecretKey = "Secret")
    StateService: MGT2EState.MGT2EStateService      = MGT2EState.MGT2EStateService(PlatformClientInstance = Platform)
    Record      : dict                              = {"ID": "trav-99", "Name": "Vega", "GameSystem": "MGT2E", "WebURL": "https://app.zibell.test/characters/trav-99", "DetailData": {"Characteristics": {"Strength": 8, "Dexterity": 9, "Endurance": 7, "Intelligence": 8, "Education": 7, "SocialStanding": 6}}}
    Resolver    : Mock.AsyncMock                    = Mock.AsyncMock()
    Resolver.ValidateActiveCharacter.return_value   = (True, Record, None)
    Context     : Mock.AsyncMock                    = Mock.AsyncMock()
    Context.author.id  = 1
    Context.channel_id = 2

    await BeeprCharacterCommands.SheetCharacter.callback(Context, Platform = Platform, StateService = StateService, Resolver = Resolver)
    SentEmbed = Context.respond.call_args.kwargs["embed"]
    assert SentEmbed.url == "https://app.zibell.test/characters/trav-99"
    assert len(Context.respond.call_args.kwargs["components"]) == 1

def TestMGT2ERollViewConstructs() -> None:
    StateService: MGT2EState.MGT2EStateService = MGT2EState.MGT2EStateService()
    Record      : dict                         = {"ID": "t1", "Name": "Vega", "DetailData": {"Characteristics": {"Dexterity": 10}, "Skills": {"Pilot": 2}}}
    ViewInstance: MGT2ERollView.MGT2ERollView  = MGT2ERollView.MGT2ERollView(StateService = StateService, CharacterRecord = Record, InvokerDiscordID = 123)
    assert len(ViewInstance.children) >= 3
