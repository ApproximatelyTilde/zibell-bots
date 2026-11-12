import typing                                         as Typing
import uuid                                           as UUIDLibrary
import arc                                            as Arc
import hikari                                         as Hikari
import miru                                           as Miru
import Common.Application.Components.InitiativeControls as InitiativeControls
import Common.Services.EncounterManagerService        as EncounterManager
import Common.Services.TargetResolverService          as TargetResolver
import Beepr.Services.MGT2EStateService               as MGT2EState

COLOR_MGT2E_EMBED  : int = 0x005E5E
COLOR_SUCCESS_EMBED: int = 0x005E00
COLOR_FAILURE_EMBED: int = 0xA60000

Plugin         : Arc.GatewayPlugin = Arc.GatewayPlugin("BeeprCombatCommands")
InitiativeGroup: Arc.SlashGroup    = Plugin.include_slash_group("init", "Manage Mongoose Traveller combat initiative.")
InitAddSubGroup: Arc.SlashSubGroup = InitiativeGroup.include_subgroup("add", "Add a monster or companion to initiative.")

@Plugin.include
@Arc.slash_command("damage", "Apply physical damage (or negative value to heal) to a Traveller or combatant.")
async def DamageCommand(Context: Arc.GatewayContext, Amount: Arc.Option[int, Arc.IntParams("Damage amount (use negative number to heal).", name = "amount")], Attribute: Arc.Option[Typing.Optional[str], Arc.StrParams("Overflow attribute: STR or DEX.", name = "attribute")] = None, Target: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional combatant name or @mention.", name = "target")] = None, IgnoreArmor: Arc.Option[bool, Arc.BoolParams("Ignore automatic armor damage reduction.", name = "ignore")] = False, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter     : Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    TargetCombatant: Typing.Optional[EncounterManager.CombatantEntry] = None
    TargetRecord  : Typing.Optional[dict[str, Typing.Any]]            = None

    if Target and Target.strip():
        Resolved: Typing.Optional[TargetResolver.ResolvedTarget] = await Resolver.ResolveSingleTarget(Target.strip(), Context.channel_id, Encounter = Encounter)
        if (Resolved is None):
            await Context.respond(f"Could not resolve target `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        TargetCombatant = Resolved.Combatant if (not Resolved.IsSynthetic) else None
        TargetRecord    = Resolved.CharacterRecord

    else:
        IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
        if (not IsValid) or (ActiveRecord is None):
            await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        TargetRecord = ActiveRecord
        if (Encounter is not None):
            TargetCombatant = Encounter.FindCombatant(str(ActiveRecord.get("Name", "")))

    Characteristics   : dict[str, int] = {}
    MaxCharacteristics: dict[str, int] = {}
    ArmorProtection   : int            = 0
    DisplayName       : str            = "Traveller"

    if (TargetCombatant is not None):
        DisplayName        = TargetCombatant.Name
        Characteristics    = dict(TargetCombatant.Characteristics or {"Endurance": TargetCombatant.CurrentHitPoints, "Strength": 7, "Dexterity": 7})
        MaxCharacteristics = dict(TargetCombatant.MaxCharacteristics or Characteristics)
        ArmorProtection    = TargetCombatant.ArmorProtection

    elif (TargetRecord is not None):
        DisplayName        = str(TargetRecord.get("Name", "Traveller"))
        DetailData: dict   = TargetRecord.get("DetailData", {})
        Characteristics    = dict(DetailData.get("Characteristics", {"Endurance": 7, "Strength": 7, "Dexterity": 7}))
        MaxCharacteristics = dict(DetailData.get("MaxCharacteristics", Characteristics))
        ArmorData          = DetailData.get("Armor", {})
        ArmorProtection    = int(ArmorData.get("Protection", 0)) if isinstance(ArmorData, dict) else int(ArmorData or 0)

    if (Amount < 0):
        UpdatedStats, SummaryText = StateService.ApplyPhysicalHealing(Characteristics, MaxCharacteristics, abs(Amount), TargetAttribute = Attribute)
        EmbedTitle: str           = f"{DisplayName}: Healed {abs(Amount)}"
        EmbedColor: int           = COLOR_SUCCESS_EMBED

    else:
        EffectiveDamage: int = Amount if IgnoreArmor else max(0, Amount - ArmorProtection)
        UpdatedStats, SummaryText = StateService.ApplyPhysicalDamage(Characteristics, EffectiveDamage, TargetAttribute = Attribute)
        ArmorNote: str            = " (armor ignored)" if IgnoreArmor else (f" ({Amount} - {ArmorProtection} Armor)" if (ArmorProtection > 0) else "")
        EmbedTitle                = f"{DisplayName}: Took {EffectiveDamage} Damage{ArmorNote}"
        EmbedColor                = COLOR_FAILURE_EMBED

    if (TargetCombatant is not None):
        TargetCombatant.Characteristics  = UpdatedStats
        TargetCombatant.CurrentHitPoints = int(UpdatedStats.get("Endurance", TargetCombatant.CurrentHitPoints))
        await Encounters.SaveEncounterAsync(Context.channel_id)

    if (TargetRecord is not None):
        TargetRecord.setdefault("DetailData", {})["Characteristics"] = UpdatedStats
        await StateService.SaveStateToPlatformAsync(TargetRecord)

    ResultEmbed: Hikari.Embed = Hikari.Embed(title = EmbedTitle, description = SummaryText, color = Hikari.Color.from_int(EmbedColor))
    ResultEmbed.set_footer(text = "Beepr │ Mongoose Traveller Combat")
    await Context.respond(embed = ResultEmbed)

@InitiativeGroup.include
@Arc.slash_subcommand("status", "Show the current encounter status.")
async def ShowEncounterStatus(Context: Arc.GatewayContext, Encounters: EncounterManager.EncounterManagerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ViewInstance : InitiativeControls.InitiativeControlsView = InitiativeControls.InitiativeControlsView(Encounters, Context.channel_id, MiruClient = MiruClient)
    ResponseProxy: Typing.Any                                = await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)), components = ViewInstance)
    BoundMessage : Typing.Any                                = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
    MiruClient.start_view(ViewInstance, bind_to = BoundMessage)

@InitiativeGroup.include
@Arc.slash_subcommand("begin", "Start a new combat encounter in this channel.")
async def BeginEncounter(Context: Arc.GatewayContext, Mode: Arc.Option[str, Arc.StrParams("Initiative mode.", name = "mode", choices = ["Standard", "Popcorn"])] = "Standard", Encounters: EncounterManager.EncounterManagerService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    Encounter    : EncounterManager.CombatEncounter          = await Encounters.CreateEncounterAsync(Context.channel_id, GuildID = Context.guild_id, GameSystem = "MGT2E", InitiativeMode = Mode)
    ViewInstance : InitiativeControls.InitiativeControlsView = InitiativeControls.InitiativeControlsView(Encounters, Context.channel_id, MiruClient = MiruClient)
    ResponseProxy: Typing.Any                                = await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)), components = ViewInstance)
    BoundMessage : Typing.Any                                = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
    MiruClient.start_view(ViewInstance, bind_to = BoundMessage)

@InitiativeGroup.include
@Arc.slash_subcommand("end", "End the active combat encounter.")
async def EndEncounter(Context: Arc.GatewayContext, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Ended: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.EndEncounterAsync(Context.channel_id)
    if (Ended is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Context.respond(embed = Encounters.FormatEncounterEmbed(Ended))

@InitiativeGroup.include
@Arc.slash_subcommand("join", "Join the active combat encounter with your Traveller.")
async def JoinEncounter(Context: Arc.GatewayContext, Bonus: Arc.Option[int, Arc.IntParams("Optional initiative modifier.", name = "bonus")] = 0, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter. Start one with `/init begin`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData     : dict = ActiveRecord.get("DetailData", {})
    Characteristics: dict = DetailData.get("Characteristics", {})
    DexScore       : int  = int(Characteristics.get("Dexterity", 7))
    DexDM          : int  = StateService.CalculateCharacteristicModifier(DexScore)
    InitOutcome    : MGT2EState.MGT2ERollOutcome = StateService.EvaluateRoll(Modifier = DexDM + Bonus)
    Entry          : EncounterManager.CombatantEntry = Resolver.BuildSyntheticCombatantFromRecord(ActiveRecord, ControllerDiscordID = str(Context.author.id))
    Entry.Initiative = InitOutcome.Total
    Encounter.AddCombatant(Entry)
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"**{Entry.Name}** joined initiative with **{Entry.Initiative}** ({InitOutcome.BreakdownString}).")

@InitAddSubGroup.include
@Arc.slash_subcommand("monster", "Add an NPC or creature to initiative.")
async def AddMonsterToEncounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Combatant name.", name = "name")], Initiative: Arc.Option[int, Arc.IntParams("Initiative score.", name = "initiative")], Endurance: Arc.Option[int, Arc.IntParams("Endurance score.", name = "endurance")] = 7, Armor: Arc.Option[int, Arc.IntParams("Armor protection.", name = "armor")] = 0, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter. Start one with `/init begin`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Characteristics: dict[str, int]                  = {"Endurance": Endurance, "Strength": 7, "Dexterity": 7}
    Entry          : EncounterManager.CombatantEntry = EncounterManager.CombatantEntry(ID = str(UUIDLibrary.uuid4()), Name = Name.strip(), Initiative = Initiative, CurrentHitPoints = Endurance, MaxHitPoints = Endurance, ArmorProtection = Armor, IsMonster = True, Characteristics = Characteristics, MaxCharacteristics = dict(Characteristics))
    Encounter.AddCombatant(Entry)
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Added **{Entry.Name}** (Init `{Initiative}`, END `{Endurance}`, Armor `{Armor}`).")

@InitAddSubGroup.include
@Arc.slash_subcommand("companion", "Add a companion or vehicle to initiative.")
async def AddCompanionToEncounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], Initiative: Arc.Option[int, Arc.IntParams("Initiative score.", name = "initiative")] = 0, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter. Start one with `/init begin`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Entry           : EncounterManager.CombatantEntry = Resolver.BuildSyntheticCombatantFromRecord(FoundRecord, ControllerDiscordID = str(Context.author.id))
    Entry.Initiative                                  = Initiative
    Encounter.AddCombatant(Entry)
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Added **{Entry.Name}** ({Entry.EntityType}) to initiative with **{Initiative}**.")

@InitiativeGroup.include
@Arc.slash_subcommand("next", "Advance to the next combatant's turn.")
async def NextTurn(Context: Arc.GatewayContext, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Encounter.AdvanceTurn()
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)))

@InitiativeGroup.include
@Arc.slash_subcommand("prev", "Return to the previous combatant's turn.")
async def PreviousTurn(Context: Arc.GatewayContext, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Encounter.PreviousTurn()
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)))

@InitiativeGroup.include
@Arc.slash_subcommand("armor", "Update a combatant's armor protection value.")
async def CombatantArmor(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Value: Arc.Option[int, Arc.IntParams("New armor protection rating.", name = "value")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant.ArmorProtection = max(0, Value)
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Set **{Combatant.Name}**'s armor protection to **{Combatant.ArmorProtection}**.")

@InitiativeGroup.include
@Arc.slash_subcommand("round", "Set the current combat round number.")
async def SetEncounterRound(Context: Arc.GatewayContext, Round: Arc.Option[int, Arc.IntParams("Round number.", name = "round", min = 1)], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Encounter.RoundNumber = Round
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Round number set to **{Round}**.")

@InitiativeGroup.include
@Arc.slash_subcommand("note", "Attach or clear a note on a combatant.")
async def CombatantNote(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Text: Arc.Option[Typing.Optional[str], Arc.StrParams("Note text (omit to clear).", name = "text")] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant.Note = Text.strip() if (Text and Text.strip()) else None
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Updated note for **{Combatant.Name}**.")

@InitiativeGroup.include
@Arc.slash_subcommand("reroll", "Reroll initiative for all combatants.")
async def RerollInitiative(Context: Arc.GatewayContext, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    for Combatant in Encounter.Combatants:
        Combatant.Initiative = StateService.EvaluateRoll(Modifier = Combatant.InitiativeBonus).Total

    Encounter.SortCombatants()
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)))

@InitiativeGroup.include
@Arc.slash_subcommand("condition", "Toggle a condition tag on a combatant.")
async def CombatantCondition(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Name: Arc.Option[str, Arc.StrParams("Condition name.", name = "name")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    NormalizedCondition: str = Name.strip().title()
    if (NormalizedCondition in Combatant.Conditions):
        Combatant.Conditions.remove(NormalizedCondition)
        MessageText: str = f"Removed condition **{NormalizedCondition}** from **{Combatant.Name}**."

    else:
        Combatant.Conditions.append(NormalizedCondition)
        MessageText = f"Added condition **{NormalizedCondition}** to **{Combatant.Name}**."

    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(MessageText)

@InitiativeGroup.include
@Arc.slash_subcommand("remove", "Remove a combatant from the encounter.")
async def RemoveCombatant(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Removed: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.RemoveCombatant(Target)
    if (Removed is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Removed **{Removed.Name}** from combat.")

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
