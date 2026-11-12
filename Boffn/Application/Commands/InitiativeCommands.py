import typing                                         as Typing
import uuid                                           as UUIDLibrary
import arc                                            as Arc
import hikari                                         as Hikari
import miru                                           as Miru
import Common.Application.Components.InitiativeControls as InitiativeControls
import Common.Services.DiceService                    as Dice
import Common.Services.EncounterManagerService        as EncounterManager
import Common.Services.TargetResolverService          as TargetResolver
import Boffn.Services.CharacterStateService           as CharacterState
import Boffn.Services.DND5EPlatformClient             as DND5EPlatform

Plugin            : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnInitiativeCommands")
InitiativeGroup   : Arc.SlashGroup    = Plugin.include_slash_group("init", "Manage Dungeons & Dragons combat initiative.")
InitAddSubGroup   : Arc.SlashSubGroup = InitiativeGroup.include_subgroup("add", "Add a monster or companion to initiative.")
InitEffectSubGroup: Arc.SlashSubGroup = InitiativeGroup.include_subgroup("effect", "Manage combatant effects and conditions.")
InitOptionSubGroup: Arc.SlashSubGroup = InitiativeGroup.include_subgroup("options", "Configure initiative and combatant options.")

@InitiativeGroup.include
@Arc.slash_subcommand("status", "Show the active encounter status.")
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
    Encounter    : EncounterManager.CombatEncounter          = await Encounters.CreateEncounterAsync(Context.channel_id, GuildID = Context.guild_id, GameSystem = "DND5E", InitiativeMode = Mode)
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
@Arc.slash_subcommand("join", "Join combat with your active character.")
async def JoinEncounter(Context: Arc.GatewayContext, Bonus: Arc.Option[int, Arc.IntParams("Optional initiative modifier.", name = "bonus")] = 0, Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter. Start one with `/init begin`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    InitBonus: int              = int(ActiveRecord.get("DetailData", {}).get("InitiativeBonus", 0)) + Bonus
    Outcome  : Dice.RollOutcome = DiceRoller.EvaluateRoll(f"1d20{"+" if (InitBonus >= 0) else ""}{InitBonus}")
    Entry    : EncounterManager.CombatantEntry = Resolver.BuildSyntheticCombatantFromRecord(ActiveRecord, ControllerDiscordID = str(Context.author.id))
    Entry.Initiative = Outcome.Total
    Encounter.AddCombatant(Entry)
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"**{Entry.Name}** joined initiative with **{Entry.Initiative}** ({Outcome.Breakdown}).")

@InitAddSubGroup.include
@Arc.slash_subcommand("monster", "Add one or more monsters to initiative.")
async def AddMonsterToEncounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Monster name.", name = "name")], Count: Arc.Option[int, Arc.IntParams("Number of monsters to add.", name = "count", min = 1, max = 20)] = 1, Initiative: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional fixed initiative score.", name = "initiative")] = None, MaxHP: Arc.Option[int, Arc.IntParams("Max hit points.", name = "hp")] = 10, AC: Arc.Option[int, Arc.IntParams("Armor class.", name = "ac")] = 10, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter. Start one with `/init begin`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    MonsterData: Typing.Optional[dict[str, Typing.Any]] = await Platform.FetchMonsterDetails(Name.strip())
    AddedNames : list[str]                              = []
    for Index in range(1, Count + 1):
        LabelName: str = f"{Name.strip()} {Index}" if (Count > 1) else Name.strip()
        InitScore: int = Initiative if (Initiative is not None) else DiceRoller.EvaluateRoll("1d20").Total
        Entry    : EncounterManager.CombatantEntry = EncounterManager.CombatantEntry(ID = str(UUIDLibrary.uuid4()), Name = LabelName, Initiative = InitScore, CurrentHitPoints = MaxHP, MaxHitPoints = MaxHP, ArmorClass = AC, IsMonster = True, MonsterData = MonsterData)
        Encounter.AddCombatant(Entry)
        AddedNames.append(f"**{LabelName}** (`{InitScore}`)")

    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond("Added to initiative: " + ", ".join(AddedNames))

@InitAddSubGroup.include
@Arc.slash_subcommand("companion", "Add a companion or vehicle to initiative.")
async def AddCompanionToEncounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], Initiative: Arc.Option[int, Arc.IntParams("Initiative score.", name = "initiative")] = 0, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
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
@Arc.slash_subcommand("pass", "Pass the active turn in Popcorn initiative.")
async def PassTurnCommand(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index to pass turn to.", name = "target")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    PassedTo, RoundNumber, RoundWrapped = Encounter.PassTurn(Target)
    if (PassedTo is None):
        await Context.respond(f"Could not pass turn to `{Target}` (not found or already acted).", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Encounters.SaveEncounterAsync(Context.channel_id)
    RoundText: str = f" (Round {RoundNumber}!)" if RoundWrapped else ""
    await Context.respond(f"Passed turn to **{PassedTo.Name}**{RoundText}.", embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)))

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
@Arc.slash_subcommand("hp", "Adjust a combatant's HP and/or temporary HP.")
async def CombatantHitPoints(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("HP change (positive heal, negative damage).", name = "hp")] = None, Temp: Arc.Option[Typing.Optional[int], Arc.IntParams("Set temporary HP.", name = "temp")] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    if (Temp is not None):
        Combatant.TemporaryHitPoints = max(0, Temp)

    if (Delta is not None):
        if (Delta < 0):
            DamageAmount: int = abs(Delta)
            Absorbed    : int = min(Combatant.TemporaryHitPoints, DamageAmount)
            Combatant.TemporaryHitPoints -= Absorbed
            Combatant.CurrentHitPoints    = max(0, Combatant.CurrentHitPoints - (DamageAmount - Absorbed))

        else:
            Combatant.CurrentHitPoints = min(Combatant.MaxHitPoints, Combatant.CurrentHitPoints + Delta)

    await Encounters.SaveEncounterAsync(Context.channel_id)
    TempText: str = f" (+{Combatant.TemporaryHitPoints} temp)" if (Combatant.TemporaryHitPoints > 0) else ""
    await Context.respond(f"**{Combatant.Name}**: {Combatant.CurrentHitPoints}/{Combatant.MaxHitPoints}{TempText} HP")

@InitiativeGroup.include
@Arc.slash_subcommand("ac", "Set a combatant's armor class.")
async def CombatantArmorClass(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Value: Arc.Option[int, Arc.IntParams("New AC value.", name = "value")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant.ArmorClass = Value
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Set **{Combatant.Name}**'s AC to **{Value}**.")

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
async def RerollInitiative(Context: Arc.GatewayContext, Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    for Combatant in Encounter.Combatants:
        Bonus: int = Combatant.InitiativeBonus
        Combatant.Initiative = DiceRoller.EvaluateRoll(f"1d20{"+" if (Bonus >= 0) else ""}{Bonus}").Total

    Encounter.SortCombatants()
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(embed = Encounters.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.author.id)))

@InitEffectSubGroup.include
@Arc.slash_subcommand("add", "Add a tracked effect to a combatant.")
async def AddEffectCommand(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Name: Arc.Option[str, Arc.StrParams("Effect name.", name = "name")], Duration: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional duration in rounds.", name = "duration", min = 1)] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant.ActiveEffects.append({"Name": Name.strip(), "Duration": Duration})
    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Added effect **{Name.strip()}** to **{Combatant.Name}**.")

@InitEffectSubGroup.include
@Arc.slash_subcommand("remove", "Remove a tracked effect from a combatant.")
async def RemoveEffectCommand(Context: Arc.GatewayContext, Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Name: Arc.Option[str, Arc.StrParams("Effect name.", name = "name")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Target)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Target}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    TargetLower: str = Name.strip().lower()
    BeforeCount: int = len(Combatant.ActiveEffects)
    Combatant.ActiveEffects = [Effect for Effect in Combatant.ActiveEffects if (str(Effect.get("Name", "")).lower() != TargetLower)]
    if (len(Combatant.ActiveEffects) == BeforeCount):
        await Context.respond(f"Effect `{Name}` was not found on **{Combatant.Name}**.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Encounters.SaveEncounterAsync(Context.channel_id)
    await Context.respond(f"Removed effect **{Name.strip()}** from **{Combatant.Name}**.")

@InitEffectSubGroup.include
@Arc.slash_subcommand("condition", "Toggle a condition on a combatant.")
async def EffectConditionCommand(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Condition name.", name = "name")], Target: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "target")], Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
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

@InitOptionSubGroup.include
@Arc.slash_subcommand("combatant", "Configure per-combatant options (maxhp, ac, note, hidden).")
async def OptionCombatantCommand(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Combatant name or index.", name = "name")], MaxHP: Arc.Option[Typing.Optional[int], Arc.IntParams("Override maximum HP.", name = "maxhp", min = 1)] = None, AC: Arc.Option[Typing.Optional[int], Arc.IntParams("Override AC.", name = "ac")] = None, Note: Arc.Option[Typing.Optional[str], Arc.StrParams("Set combatant note.", name = "note")] = None, Hidden: Arc.Option[Typing.Optional[bool], Arc.BoolParams("Hide or reveal combatant.", name = "hidden")] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Combatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(Name)
    if (Combatant is None):
        await Context.respond(f"Could not find combatant `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Changes: list[str] = []
    if (MaxHP is not None):
        Combatant.MaxHitPoints     = MaxHP
        Combatant.CurrentHitPoints = min(Combatant.CurrentHitPoints, MaxHP)
        Changes.append(f"Max HP = `{MaxHP}`")

    if (AC is not None):
        Combatant.ArmorClass = AC
        Changes.append(f"AC = `{AC}`")

    if (Note is not None):
        Combatant.Note = Note.strip() or None
        Changes.append("Note updated")

    if (Hidden is not None):
        Combatant.IsHidden = Hidden
        Changes.append(f"Hidden = `{Hidden}`")

    await Encounters.SaveEncounterAsync(Context.channel_id)
    Summary: str = ", ".join(Changes) if Changes else "No changes specified."
    await Context.respond(f"Updated **{Combatant.Name}**: {Summary}")

@InitOptionSubGroup.include
@Arc.slash_subcommand("encounter", "Configure encounter-wide initiative options.")
async def OptionEncounterCommand(Context: Arc.GatewayContext, Mode: Arc.Option[Typing.Optional[str], Arc.StrParams("Switch initiative mode.", name = "mode", choices = ["Standard", "Popcorn"])] = None, Round: Arc.Option[Typing.Optional[int], Arc.IntParams("Set round number.", name = "round", min = 1)] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject()) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Changes: list[str] = []
    if (Mode is not None):
        Encounter.InitiativeMode = Mode
        if (Mode == "Popcorn"):
            Encounter.RemainingInRound = [Entry.ID for Entry in Encounter.Combatants]

        else:
            Encounter.SortCombatants()

        Changes.append(f"Mode = `{Mode}`")

    if (Round is not None):
        Encounter.RoundNumber = Round
        Changes.append(f"Round = `{Round}`")

    await Encounters.SaveEncounterAsync(Context.channel_id)
    Summary: str = ", ".join(Changes) if Changes else "No changes specified."
    await Context.respond(f"Updated encounter options: {Summary}")

@InitiativeGroup.include
@Arc.slash_subcommand("remove", "Remove a combatant from combat.")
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

async def ExecuteMonsterAction(Context: Arc.GatewayContext, AttackerName: str, ActionName: str, TargetName: Typing.Optional[str], Encounters: EncounterManager.EncounterManagerService, DiceRoller: Dice.DiceRollerService) -> None:
    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    if (Encounter is None):
        await Context.respond("No active combat encounter in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Attacker: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(AttackerName)
    if (Attacker is None):
        await Context.respond(f"Could not find attacker `{AttackerName}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    AttackRoll: Dice.RollOutcome = DiceRoller.EvaluateRoll("1d20")
    TargetText: str              = f" against **{TargetName}**" if TargetName else ""
    await Context.respond(f"**{Attacker.Name}** uses **{ActionName}**{TargetText}: {AttackRoll.Breakdown} = **{AttackRoll.Total}**")

@InitiativeGroup.include
@Arc.slash_subcommand("action", "Execute a combatant action in initiative.")
async def CombatantActionCommand(Context: Arc.GatewayContext, Attacker: Arc.Option[str, Arc.StrParams("Combatant name.", name = "attacker")], Action: Arc.Option[str, Arc.StrParams("Action name.", name = "action")], Target: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional target name.", name = "target")] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    await ExecuteMonsterAction(Context, Attacker, Action, Target, Encounters, DiceRoller)

@InitiativeGroup.include
@Arc.slash_subcommand("attack", "Execute a combatant attack in initiative.")
async def MonsterAttackCommand(Context: Arc.GatewayContext, Attacker: Arc.Option[str, Arc.StrParams("Combatant name.", name = "attacker")], Action: Arc.Option[str, Arc.StrParams("Attack name.", name = "action")], Target: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional target name.", name = "target")] = None, Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    await ExecuteMonsterAction(Context, Attacker, Action, Target, Encounters, DiceRoller)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
