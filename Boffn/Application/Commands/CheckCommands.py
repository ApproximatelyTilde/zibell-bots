import re                                           as RegularExpressions
import typing                                       as Typing
import arc                                          as Arc
import hikari                                       as Hikari
import miru                                         as Miru
import Common.Application.Components.RollRequestView as RollRequestView
import Common.Services.DiceService                  as Dice
import Common.Services.EncounterManagerService      as EncounterManager
import Common.Services.TargetResolverService        as TargetResolver
import Boffn.Application.Components.DND5ERollView   as DND5ERollView
import Boffn.Services.CharacterStateService         as CharacterState

COLOR_STANDARD_ROLL: int = 0x0030A6
COLOR_CRITICAL_HIT : int = 0x005E00
COLOR_CRITICAL_MISS: int = 0xA60000

Plugin: Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnCheckCommands")

def ResolveMonsterModifierDND5E(MonsterData: dict[str, Typing.Any], CheckQuery: str, RollType: str) -> int:
    QueryLower  : str            = CheckQuery.strip().lower()
    AbilShortMap: dict[str, str] = {"strength": "str", "dexterity": "dex", "constitution": "con", "intelligence": "int", "wisdom": "wis", "charisma": "cha"}
    if (RollType.lower() == "save"):
        AbilityFullName: str        = CharacterState.ABILITY_ALIASES.get(QueryLower, "Dexterity")
        ShortKey       : str        = AbilShortMap.get(AbilityFullName.lower(), "dex")
        SavesDictionary: Typing.Any = MonsterData.get("save", {})
        if isinstance(SavesDictionary, dict) and (ShortKey in SavesDictionary):
            RawSaveValue: str = str(SavesDictionary[ShortKey]).replace("+", "").strip()
            if RawSaveValue.lstrip("-").isdigit():
                return int(RawSaveValue)

        return (int(MonsterData.get(ShortKey, 10)) - 10) // 2

    if (QueryLower in CharacterState.ABILITY_ALIASES):
        AbilityFullName = CharacterState.ABILITY_ALIASES[QueryLower]
        ShortKey        = AbilShortMap.get(AbilityFullName.lower(), "str")
        return (int(MonsterData.get(ShortKey, 10)) - 10) // 2

    ResolvedSkill   : str  = CharacterState.SKILL_ALIASES.get(QueryLower, QueryLower)
    SkillsDictionary: dict = MonsterData.get("skill", {})
    if isinstance(SkillsDictionary, dict):
        for SkillKey, SkillValue in SkillsDictionary.items():
            if (SkillKey.strip().lower() == ResolvedSkill):
                RawSkillValue: str = str(SkillValue).replace("+", "").strip()
                if RawSkillValue.lstrip("-").isdigit():
                    return int(RawSkillValue)

    MappedAbility: str = CharacterState.SKILL_ABILITY_MAPPING.get(ResolvedSkill, "Wisdom")
    ShortKey           = AbilShortMap.get(MappedAbility.lower(), "wis")
    return (int(MonsterData.get(ShortKey, 10)) - 10) // 2

def ComputeDND5ERollSummary(StateService: CharacterState.CharacterStateService, DiceRoller: Dice.DiceRollerService, RecordOrCombatant: Typing.Any, CheckQuery: str, RollType: str, TargetDC: Typing.Optional[int], AdvantageState: int, Bonus: int) -> str:
    BaseModifier: int = 0
    if isinstance(RecordOrCombatant, dict):
        DetailData: dict = RecordOrCombatant.get("DetailData", {})
        if (RollType.lower() == "save"):
            _, BaseModifier, _ = StateService.GetSavingThrowModifier(DetailData, CheckQuery)

        elif (CheckQuery.strip().lower() in CharacterState.ABILITY_ALIASES):
            _, _, BaseModifier = StateService.GetAbilityModifier(DetailData, CheckQuery)
            if StateService.HasJackOfAllTrades(DetailData):
                BaseModifier += int(DetailData.get("ProficiencyBonus", 2)) // 2

        else:
            _, _, BaseModifier, _ = StateService.GetSkillModifier(DetailData, CheckQuery)

    elif isinstance(RecordOrCombatant, EncounterManager.CombatantEntry) and (RecordOrCombatant.MonsterData is not None):
        BaseModifier = ResolveMonsterModifierDND5E(RecordOrCombatant.MonsterData, CheckQuery, RollType)

    TotalMod: int              = BaseModifier + Bonus
    DicePart: str              = "2d20kh1" if (AdvantageState > 0) else ("2d20kl1" if (AdvantageState < 0) else "1d20")
    Formula : str              = f"{DicePart}{"+" if (TotalMod >= 0) else ""}{TotalMod}"
    Outcome : Dice.RollOutcome = DiceRoller.EvaluateRoll(Formula)
    if (TargetDC is not None):
        IsSuccess: bool = ((Outcome.Total >= TargetDC) or Outcome.IsCriticalHit) and (not Outcome.IsCriticalMiss)
        Badge    : str  = " — ✅ Success" if IsSuccess else " — ❌ Failure"

    else:
        Badge = " — 🎯 Crit!" if Outcome.IsCriticalHit else (" — 💥 Crit Miss!" if Outcome.IsCriticalMiss else "")

    return f"{Outcome.Breakdown} = **{Outcome.Total}**{Badge}"

@Plugin.include
@Arc.slash_command("check", "Perform an ability/skill check (or passive score).")
async def CheckCommand(Context: Arc.GatewayContext, Name: Arc.Option[Typing.Optional[str], Arc.StrParams("Skill or ability name (omit for interactive UI).", name = "name")] = None, Passive: Arc.Option[bool, Arc.BoolParams("Show passive score instead of rolling.", name = "passive")] = False, DC: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional target DC.", name = "dc")] = None, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Bonus: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "bonus")] = 0, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    AdvState     : int  = 1 if (Advantage == "Advantage") else (-1 if (Advantage == "Disadvantage") else 0)
    DetailData   : dict = ActiveRecord.get("DetailData", {})
    CharacterName: str  = str(ActiveRecord.get("Name", "Hero"))

    if (Name is None) or (not Name.strip()):
        ViewInstance : DND5ERollView.DND5ERollView = DND5ERollView.DND5ERollView(StateService = StateService, CharacterRecord = ActiveRecord, DiceRoller = DiceRoller, InitialMode = "Check", TargetDC = DC, AdvantageState = AdvState, SituationalBonus = Bonus, InvokerDiscordID = int(Context.author.id), TargetResolverInstance = Resolver)
        PromptEmbed  : Hikari.Embed                = Hikari.Embed(title = f"{CharacterName}: Interactive Check", description = "Choose an ability/skill and advantage state, then click **Roll d20**.", color = Hikari.Color.from_int(COLOR_STANDARD_ROLL))
        ResponseProxy: Typing.Any                  = await Context.respond(embed = PromptEmbed, components = ViewInstance)
        BoundMessage : Typing.Any                  = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
        MiruClient.start_view(ViewInstance, bind_to = BoundMessage)
        return

    CleanQuery: str = Name.strip()
    if (CleanQuery.lower() in CharacterState.ABILITY_ALIASES):
        Label, _, BaseMod = StateService.GetAbilityModifier(DetailData, CleanQuery)
        if StateService.HasJackOfAllTrades(DetailData):
            BaseMod += int(DetailData.get("ProficiencyBonus", 2)) // 2

    else:
        Label, _, BaseMod, _ = StateService.GetSkillModifier(DetailData, CleanQuery)

    if Passive:
        PassiveTotal: int          = 10 + BaseMod + Bonus + (5 if (AdvState > 0) else (-5 if (AdvState < 0) else 0))
        PassiveEmbed: Hikari.Embed = Hikari.Embed(title = f"{CharacterName}: Passive {Label}", description = f"# **{PassiveTotal}**", color = Hikari.Color.from_int(COLOR_STANDARD_ROLL))
        PassiveEmbed.set_footer(text = "Boffn │ Passive Score")
        await Context.respond(embed = PassiveEmbed)
        return

    TotalMod  : int              = BaseMod + Bonus
    DicePart  : str              = "2d20kh1" if (AdvState > 0) else ("2d20kl1" if (AdvState < 0) else "1d20")
    Outcome   : Dice.RollOutcome = DiceRoller.EvaluateRoll(f"{DicePart}{"+" if (TotalMod >= 0) else ""}{TotalMod}")
    EmbedColor: int              = COLOR_CRITICAL_HIT if Outcome.IsCriticalHit else (COLOR_CRITICAL_MISS if Outcome.IsCriticalMiss else COLOR_STANDARD_ROLL)
    Badge     : str              = ""
    if (DC is not None):
        IsSuccess: bool = ((Outcome.Total >= DC) or Outcome.IsCriticalHit) and (not Outcome.IsCriticalMiss)
        EmbedColor      = COLOR_CRITICAL_HIT if IsSuccess else COLOR_CRITICAL_MISS
        Badge           = f"{"✅ **Success!**" if IsSuccess else "❌ **Failure!**"} (vs DC {DC})"

    Embed: Hikari.Embed = Hikari.Embed(title = f"{CharacterName}: {Label} Check", description = f"{Outcome.Breakdown}\n\n# **{Outcome.Total}**", color = Hikari.Color.from_int(EmbedColor))
    if Badge:
        Embed.add_field(name = "DC Comparison", value = Badge, inline = False)

    Embed.set_footer(text = "Boffn │ Ability / Skill Check")
    await Context.respond(embed = Embed)

@Plugin.include
@Arc.slash_command("save", "Roll a saving throw (pass 'death' for a death saving throw).")
async def SaveCommand(Context: Arc.GatewayContext, Ability: Arc.Option[Typing.Optional[str], Arc.StrParams("Ability name or 'death' (omit for interactive UI).", name = "ability")] = None, DC: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional target DC.", name = "dc")] = None, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Bonus: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "bonus")] = 0, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    AdvState     : int  = 1 if (Advantage == "Advantage") else (-1 if (Advantage == "Disadvantage") else 0)
    DetailData   : dict = ActiveRecord.setdefault("DetailData", {})
    CharacterName: str  = str(ActiveRecord.get("Name", "Hero"))

    if (Ability is None) or (not Ability.strip()):
        ViewInstance : DND5ERollView.DND5ERollView = DND5ERollView.DND5ERollView(StateService = StateService, CharacterRecord = ActiveRecord, DiceRoller = DiceRoller, InitialMode = "Save", TargetDC = DC, AdvantageState = AdvState, SituationalBonus = Bonus, InvokerDiscordID = int(Context.author.id), TargetResolverInstance = Resolver)
        PromptEmbed  : Hikari.Embed                = Hikari.Embed(title = f"{CharacterName}: Interactive Saving Throw", description = "Choose an ability and advantage state, then click **Roll d20**.", color = Hikari.Color.from_int(COLOR_STANDARD_ROLL))
        ResponseProxy: Typing.Any                  = await Context.respond(embed = PromptEmbed, components = ViewInstance)
        BoundMessage : Typing.Any                  = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
        MiruClient.start_view(ViewInstance, bind_to = BoundMessage)
        return

    CleanAbility: str = Ability.strip().lower()
    if (CleanAbility in ("death", "ds", "deathsave")):
        DicePart   : str              = "2d20kh1" if (AdvState > 0) else ("2d20kl1" if (AdvState < 0) else "1d20")
        Outcome    : Dice.RollOutcome = DiceRoller.EvaluateRoll(DicePart)
        DeathSaves : dict             = DetailData.setdefault("DeathSaves", {"Successes": 0, "Failures": 0})
        Successes  : int              = int(DeathSaves.get("Successes", 0))
        Failures   : int              = int(DeathSaves.get("Failures", 0))
        StatusNote : str              = ""
        if Outcome.IsCriticalHit:
            DetailData.setdefault("HitPoints", {})["CurrentHitPoints"] = 1
            DeathSaves["Successes"] = 0
            DeathSaves["Failures"]  = 0
            StatusNote              = "✨ **Natural 20!** Regains 1 HP and resets death saves."
            EmbedColor: int         = COLOR_CRITICAL_HIT

        elif Outcome.IsCriticalMiss:
            Failures              = min(3, Failures + 2)
            DeathSaves["Failures"] = Failures
            StatusNote             = f"💀 **Natural 1!** 2 failures recorded ({Failures}/3)."
            EmbedColor             = COLOR_CRITICAL_MISS

        elif (Outcome.Total >= 10):
            Successes               = min(3, Successes + 1)
            DeathSaves["Successes"] = Successes
            StatusNote              = f"✅ **Success!** ({Successes}/3 successes)"
            EmbedColor              = COLOR_CRITICAL_HIT
            if (Successes >= 3):
                DeathSaves["Successes"] = 0
                DeathSaves["Failures"]  = 0
                StatusNote             += "\n🩹 **Stabilized!**"

        else:
            Failures              = min(3, Failures + 1)
            DeathSaves["Failures"] = Failures
            StatusNote             = f"❌ **Failure!** ({Failures}/3 failures)"
            EmbedColor             = COLOR_CRITICAL_MISS
            if (Failures >= 3):
                StatusNote += f"\n💀 **{CharacterName} has died from 3 death save failures!**"

        await StateService.SaveStateToPlatformAsync(ActiveRecord)
        Embed: Hikari.Embed = Hikari.Embed(title = f"{CharacterName}: Death Saving Throw", description = f"{Outcome.Breakdown}\n\n{StatusNote}", color = Hikari.Color.from_int(EmbedColor))
        Embed.set_footer(text = "Boffn │ Death Save")
        await Context.respond(embed = Embed)
        return

    AbilityTitle, BaseMod, _ = StateService.GetSavingThrowModifier(DetailData, CleanAbility)
    TotalMod                 = BaseMod + Bonus
    DicePart                 = "2d20kh1" if (AdvState > 0) else ("2d20kl1" if (AdvState < 0) else "1d20")
    Outcome                  = DiceRoller.EvaluateRoll(f"{DicePart}{"+" if (TotalMod >= 0) else ""}{TotalMod}")
    EmbedColor               = COLOR_CRITICAL_HIT if Outcome.IsCriticalHit else (COLOR_CRITICAL_MISS if Outcome.IsCriticalMiss else COLOR_STANDARD_ROLL)
    Badge: str               = ""
    if (DC is not None):
        IsSuccess: bool = ((Outcome.Total >= DC) or Outcome.IsCriticalHit) and (not Outcome.IsCriticalMiss)
        EmbedColor      = COLOR_CRITICAL_HIT if IsSuccess else COLOR_CRITICAL_MISS
        Badge           = f"{"✅ **Success!**" if IsSuccess else "❌ **Failure!**"} (vs DC {DC})"

    Embed = Hikari.Embed(title = f"{CharacterName}: {AbilityTitle} Saving Throw", description = f"{Outcome.Breakdown}\n\n# **{Outcome.Total}**", color = Hikari.Color.from_int(EmbedColor))
    if Badge:
        Embed.add_field(name = "DC Comparison", value = Badge, inline = False)

    Embed.set_footer(text = "Boffn │ Saving Throw")
    await Context.respond(embed = Embed)

@Plugin.include
@Arc.slash_command("request", "Create a GM roll request for Dungeons & Dragons players.")
async def RequestRollCommand(Context: Arc.GatewayContext, Check: Arc.Option[str, Arc.StrParams("Skill or ability to request.", name = "check")], RollType: Arc.Option[str, Arc.StrParams("Check or Saving Throw.", name = "type", choices = ["Check", "Save"])] = "Check", Targets: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional comma/space-separated @mentions or combatant names.", name = "targets")] = None, DC: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional target DC.", name = "dc")] = None, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Bonus: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "bonus")] = 0, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    AdvState : int = 1 if (Advantage == "Advantage") else (-1 if (Advantage == "Disadvantage") else 0)
    ModeLabel: str = "Saving Throw" if (RollType == "Save") else "Check"
    TitleText: str = f"Roll Request: {Check.title()} {ModeLabel}"
    ModDesc  : str = f"**Target DC:** {DC}" if (DC is not None) else "**Target DC:** Open"
    if (AdvState > 0):
        ModDesc += " | **Advantage**"

    elif (AdvState < 0):
        ModDesc += " | **Disadvantage**"

    if (Bonus != 0):
        ModDesc += f" | **Modifier:** {Bonus:+d}"

    TargetSlots: list[RollRequestView.RollRequestSlot] = []
    if Targets and Targets.strip():
        Tokens   : list[str]                                         = [Token for Token in RegularExpressions.split(r"[\s,]+", Targets.strip()) if Token]
        Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
        Resolved : list[TargetResolver.ResolvedTarget]               = await Resolver.ResolveTargets(Tokens, Context.channel_id, Encounter = Encounter)
        for Index, Item in enumerate(Resolved):
            TargetSlots.append(RollRequestView.RollRequestSlot(SlotID = str(Index), DisplayName = Item.DisplayName, AllowedUserID = Item.ControllerDiscordID or Item.MentionedUserID, StrictUserOnly = (Item.MentionedUserID is not None), Combatant = Item.Combatant, CharacterRecord = Item.CharacterRecord))

    def SummaryCallback(RecordOrCombatant: Typing.Any) -> str:
        return ComputeDND5ERollSummary(StateService, DiceRoller, RecordOrCombatant, Check, RollType, DC, AdvState, Bonus)

    def CustomizeFactory(ActiveRecord: dict[str, Typing.Any], UserID: int, OnComplete: Typing.Callable[[str, str], Typing.Awaitable[None]]) -> tuple[Miru.View, str]:
        CustomView: DND5ERollView.DND5ERollView = DND5ERollView.DND5ERollView(StateService = StateService, CharacterRecord = ActiveRecord, DiceRoller = DiceRoller, InitialMode = RollType, SelectedQuery = Check, TargetDC = DC, AdvantageState = AdvState, SituationalBonus = Bonus, InvokerDiscordID = UserID, TargetResolverInstance = Resolver, CompletionCallback = OnComplete)
        return (CustomView, f"Customize roll for **{ActiveRecord.get("Name", "Hero")}**:")

    RequestView  : RollRequestView.RollRequestView = RollRequestView.RollRequestView(TitleText = TitleText, ModifierDescription = ModDesc, RequesterName = Context.author.username, TargetResolverInstance = Resolver, RollSummaryCallback = SummaryCallback, AccentColor = COLOR_STANDARD_ROLL, FooterLabel = "Boffn │ Dungeons & Dragons GM Roll Request", TargetSlots = TargetSlots, CustomizeFactory = CustomizeFactory, MiruClient = MiruClient)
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
