import re                                          as RegularExpressions
import typing                                      as Typing
import arc                                         as Arc
import hikari                                      as Hikari
import miru                                        as Miru
import Common.Application.Components.RollRequestView as RollRequestView
import Common.Services.EncounterManagerService     as EncounterManager
import Common.Services.TargetResolverService       as TargetResolver
import Beepr.Application.Components.MGT2ERollView  as MGT2ERollView
import Beepr.Services.MGT2EStateService            as MGT2EState

COLOR_MGT2E_EMBED  : int = 0x005E5E
COLOR_SUCCESS_EMBED: int = 0x005E00
COLOR_FAILURE_EMBED: int = 0xA60000
COLOR_ERROR_EMBED  : int = 0xA60000

Plugin: Arc.GatewayPlugin = Arc.GatewayPlugin("BeeprCheckCommands")

def ComputeMGT2ERollSummary(StateService: MGT2EState.MGT2EStateService, RecordOrCombatant: Typing.Any, CheckQuery: str, CharacteristicOverride: Typing.Optional[str], Difficulty: int, NetBoons: int, Modifier: int) -> str:
    Characteristics: dict[str, int] = {}
    Skills         : dict[str, int] = {}
    if isinstance(RecordOrCombatant, dict):
        DetailData     : dict = RecordOrCombatant.get("DetailData", {})
        Characteristics       = DetailData.get("Characteristics", {})
        Skills                = DetailData.get("Skills", {})

    elif isinstance(RecordOrCombatant, EncounterManager.CombatantEntry):
        if (RecordOrCombatant.Characteristics is not None):
            Characteristics = RecordOrCombatant.Characteristics

        if (RecordOrCombatant.MonsterData is not None):
            Skills = RecordOrCombatant.MonsterData.get("Skills", {})

    QueryLower: str = CheckQuery.strip().lower()
    if (QueryLower in MGT2EState.CHARACTERISTIC_LOOKUP):
        StatFullName: str = MGT2EState.CHARACTERISTIC_LOOKUP[QueryLower]
        StatDM      : int = StateService.CalculateCharacteristicModifier(int(Characteristics.get(StatFullName, 7)))
        SkillMod    : int = 0

    else:
        StatFullName = CharacteristicOverride if (CharacteristicOverride is not None) else StateService.GetDefaultCharacteristicForSkill(CheckQuery)
        StatDM       = StateService.CalculateCharacteristicModifier(int(Characteristics.get(StatFullName, 7)))
        SkillMod     = StateService.GetSkillModifier(Skills, CheckQuery)

    TotalMod: int                         = StatDM + SkillMod + Modifier
    Outcome : MGT2EState.MGT2ERollOutcome = StateService.EvaluateRoll(Modifier = TotalMod, NetBoons = NetBoons, TargetDifficulty = Difficulty)
    Badge   : str                         = "✅ Success" if Outcome.IsSuccess else "❌ Failure"
    return f"**{Outcome.Total}** (Effect `{Outcome.Effect:+d}`) — {Badge}"

@Plugin.include
@Arc.slash_command("check", "Perform a Mongoose Traveller skill or characteristic check.")
async def CheckCommand(Context: Arc.GatewayContext, Query: Arc.Option[Typing.Optional[str], Arc.StrParams("Skill or characteristic name (omit for interactive UI).", name = "query")] = None, Difficulty: Arc.Option[int, Arc.IntParams("Target difficulty (default 8).", name = "difficulty")] = MGT2EState.DEFAULT_DIFFICULTY_AVERAGE, Modifier: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "modifier")] = 0, Boon: Arc.Option[bool, Arc.BoolParams("Roll with Boon.", name = "boon")] = False, Bane: Arc.Option[bool, Arc.BoolParams("Roll with Bane.", name = "bane")] = False, Characteristic: Arc.Option[Typing.Optional[str], Arc.StrParams("Override governing characteristic (e.g. STR, DEX, EDU).", name = "characteristic")] = None, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    if Boon and Bane:
        await Context.respond("Cannot enable both `boon` and `bane` on the same check.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CharacterName: str = str(ActiveRecord.get("Name", "Traveller"))
    if (Query is None) or (not Query.strip()):
        ViewInstance: MGT2ERollView.MGT2ERollView = MGT2ERollView.MGT2ERollView(StateService = StateService, CharacterRecord = ActiveRecord, SelectedAttribute = Characteristic, TargetDifficulty = Difficulty, InvokerDiscordID = int(Context.author.id), TargetResolverInstance = Resolver, SituationalModifier = Modifier)
        PromptEmbed : Hikari.Embed                = Hikari.Embed(title = f"{CharacterName}: Interactive Roll", description = "Select a characteristic, skill, and Boon/Bane below, then click **Roll 2d6**.", color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
        ResponseProxy: Typing.Any                 = await Context.respond(embed = PromptEmbed, components = ViewInstance)
        BoundMessage : Typing.Any                 = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
        MiruClient.start_view(ViewInstance, bind_to = BoundMessage)
        return

    DetailData     : dict           = ActiveRecord.get("DetailData", {})
    Characteristics: dict[str, int] = DetailData.get("Characteristics", {})
    Skills         : dict[str, int] = DetailData.get("Skills", {})
    CleanQuery     : str            = Query.strip()
    QueryLower     : str            = CleanQuery.lower()
    NetBoons       : int            = 1 if Boon else (-1 if Bane else 0)

    if (QueryLower in MGT2EState.CHARACTERISTIC_LOOKUP):
        StatName : str = MGT2EState.CHARACTERISTIC_LOOKUP[QueryLower]
        StatDM   : int = StateService.CalculateCharacteristicModifier(int(Characteristics.get(StatName, 7)))
        TotalMod : int = StatDM + Modifier
        TitleText: str = f"{CharacterName}: {StatName} Check"

    else:
        StatName = StateService.NormalizeCharacteristicName(Characteristic) if Characteristic else StateService.GetDefaultCharacteristicForSkill(CleanQuery)
        StatDM   = StateService.CalculateCharacteristicModifier(int(Characteristics.get(StatName, 7)))
        SkillMod : int = StateService.GetSkillModifier(Skills, CleanQuery)
        TotalMod       = StatDM + SkillMod + Modifier
        TitleText      = f"{CharacterName}: {CleanQuery.title()} ({StatName[:3].upper()})"

    Outcome    : MGT2EState.MGT2ERollOutcome = StateService.EvaluateRoll(Modifier = TotalMod, NetBoons = NetBoons, TargetDifficulty = Difficulty)
    EmbedColor : int                         = COLOR_SUCCESS_EMBED if Outcome.IsSuccess else COLOR_FAILURE_EMBED
    ResultEmbed: Hikari.Embed                = Hikari.Embed(title = TitleText, color = Hikari.Color.from_int(EmbedColor))
    ResultEmbed.add_field(name = "Result", value = Outcome.BreakdownString, inline = False)
    ResultEmbed.add_field(name = "Outcome", value = f"**{Outcome.OutcomeDescription}**", inline = False)
    ResultEmbed.set_footer(text = "Beepr │ Mongoose Traveller Check")
    await Context.respond(embed = ResultEmbed)

@Plugin.include
@Arc.slash_command("request", "Create a GM roll request for Mongoose Traveller players.")
async def RequestRollCommand(Context: Arc.GatewayContext, Check: Arc.Option[str, Arc.StrParams("Skill or characteristic to request.", name = "check")], Targets: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional comma/space-separated @mentions or combatant names.", name = "targets")] = None, Difficulty: Arc.Option[int, Arc.IntParams("Target difficulty (default 8).", name = "difficulty")] = MGT2EState.DEFAULT_DIFFICULTY_AVERAGE, Modifier: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "modifier")] = 0, Boon: Arc.Option[bool, Arc.BoolParams("Request with Boon.", name = "boon")] = False, Bane: Arc.Option[bool, Arc.BoolParams("Request with Bane.", name = "bane")] = False, Characteristic: Arc.Option[Typing.Optional[str], Arc.StrParams("Override governing characteristic.", name = "characteristic")] = None, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    if Boon and Bane:
        await Context.respond("Cannot enable both `boon` and `bane` on a roll request.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    NetBoons : int                                           = 1 if Boon else (-1 if Bane else 0)
    StatLabel: str                                           = StateService.NormalizeCharacteristicName(Characteristic) if Characteristic else StateService.GetDefaultCharacteristicForSkill(Check)
    TitleText: str                                           = f"Roll Request: {Check.title()} ({StatLabel[:3].upper()})"
    ModDesc  : str                                           = f"**Target Difficulty:** {Difficulty}"
    if (NetBoons > 0):
        ModDesc += " | **Boon (+1)**"

    elif (NetBoons < 0):
        ModDesc += " | **Bane (-1)**"

    if (Modifier != 0):
        ModDesc += f" | **Modifier:** {Modifier:+d}"

    TargetSlots: list[RollRequestView.RollRequestSlot] = []
    if Targets and Targets.strip():
        Tokens   : list[str]                                       = [Token for Token in RegularExpressions.split(r"[\s,]+", Targets.strip()) if Token]
        Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
        Resolved : list[TargetResolver.ResolvedTarget]             = await Resolver.ResolveTargets(Tokens, Context.channel_id, Encounter = Encounter)
        for Index, Item in enumerate(Resolved):
            TargetSlots.append(RollRequestView.RollRequestSlot(SlotID = str(Index), DisplayName = Item.DisplayName, AllowedUserID = Item.ControllerDiscordID or Item.MentionedUserID, StrictUserOnly = (Item.MentionedUserID is not None), Combatant = Item.Combatant, CharacterRecord = Item.CharacterRecord))

    def SummaryCallback(RecordOrCombatant: Typing.Any) -> str:
        return ComputeMGT2ERollSummary(StateService, RecordOrCombatant, Check, Characteristic, Difficulty, NetBoons, Modifier)

    def CustomizeFactory(ActiveRecord: dict[str, Typing.Any], UserID: int, OnComplete: Typing.Callable[[str, str], Typing.Awaitable[None]]) -> tuple[Miru.View, str]:
        CustomView: MGT2ERollView.MGT2ERollView = MGT2ERollView.MGT2ERollView(StateService = StateService, CharacterRecord = ActiveRecord, SelectedSkill = Check if (Check.strip().lower() not in MGT2EState.CHARACTERISTIC_LOOKUP) else None, SelectedAttribute = Characteristic, TargetDifficulty = Difficulty, InvokerDiscordID = UserID, TargetResolverInstance = Resolver, SituationalModifier = Modifier, CompletionCallback = OnComplete)
        return (CustomView, f"Customize roll for **{ActiveRecord.get("Name", "Traveller")}**:")

    RequestView  : RollRequestView.RollRequestView = RollRequestView.RollRequestView(TitleText = TitleText, ModifierDescription = ModDesc, RequesterName = Context.author.username, TargetResolverInstance = Resolver, RollSummaryCallback = SummaryCallback, AccentColor = COLOR_MGT2E_EMBED, FooterLabel = "Beepr │ Mongoose Traveller GM Roll Request", TargetSlots = TargetSlots, CustomizeFactory = CustomizeFactory, MiruClient = MiruClient)
    ResponseProxy: Typing.Any                      = await Context.respond(embed = RequestView.BuildRequestEmbed(), components = RequestView)
    BoundMessage : Typing.Any                      = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
    RequestView.RequestMessage = BoundMessage
    MiruClient.start_view(RequestView, bind_to = BoundMessage)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
