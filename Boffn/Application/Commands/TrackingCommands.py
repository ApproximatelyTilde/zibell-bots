import typing                                as Typing
import arc                                   as Arc
import hikari                                as Hikari
import Common.Services.DiceService           as Dice
import Common.Services.TargetResolverService as TargetResolver
import Boffn.Services.CharacterStateService  as CharacterState

COLOR_TRACKING_EMBED: int = 0x0030A6
COLOR_SUCCESS_EMBED : int = 0x005E00
COLOR_ERROR_EMBED   : int = 0xA60000

Plugin   : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnTrackingCommands")
GameGroup: Arc.SlashGroup    = Plugin.include_slash_group("game", "Track hit points, spell slots, hit dice, and rests.")

@GameGroup.include
@Arc.slash_subcommand("hp", "View or adjust your character's hit points.")
async def HitPointsCommand(Context: Arc.GatewayContext, Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("HP change (positive to heal, negative for damage).", name = "delta")] = None, SetValue: Arc.Option[Typing.Optional[int], Arc.IntParams("Set HP directly.", name = "set")] = None, Temp: Arc.Option[Typing.Optional[int], Arc.IntParams("Set temporary HP.", name = "temp")] = None, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData: dict = ActiveRecord.setdefault("DetailData", {})
    HPData    : dict = DetailData.setdefault("HitPoints", {"CurrentHitPoints": 10, "MaxHitPoints": 10, "TemporaryHitPoints": 0})
    CurrentHP : int  = int(HPData.get("CurrentHitPoints", 10))
    MaxHP     : int  = int(HPData.get("MaxHitPoints", 10))
    TempHP    : int  = int(HPData.get("TemporaryHitPoints", 0))
    Changed   : bool = False

    if (Temp is not None):
        TempHP  = max(0, Temp)
        Changed = True

    if (SetValue is not None):
        CurrentHP = max(0, min(MaxHP, SetValue))
        Changed   = True

    elif (Delta is not None):
        if (Delta < 0):
            DamageAmount: int = abs(Delta)
            Absorbed    : int = min(TempHP, DamageAmount)
            TempHP           -= Absorbed
            CurrentHP         = max(0, CurrentHP - (DamageAmount - Absorbed))

        else:
            CurrentHP = min(MaxHP, CurrentHP + Delta)

        Changed = True

    if Changed:
        HPData["CurrentHitPoints"]   = CurrentHP
        HPData["TemporaryHitPoints"] = TempHP
        await StateService.SaveStateToPlatformAsync(ActiveRecord)

    TempText: str          = f" (+{TempHP} temp)" if (TempHP > 0) else ""
    Embed   : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Hit Points", description = f"**{CurrentHP}/{MaxHP}**{TempText}", color = Hikari.Color.from_int(COLOR_TRACKING_EMBED))
    Embed.set_footer(text = "Boffn │ Resource Tracking")
    await Context.respond(embed = Embed)

@GameGroup.include
@Arc.slash_subcommand("ss", "View or adjust spell slots.")
async def SpellSlotCommand(Context: Arc.GatewayContext, Level: Arc.Option[Typing.Optional[int], Arc.IntParams("Spell level (1-9).", name = "level", min = 1, max = 9)] = None, Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("Change in slots (default -1 when level given).", name = "delta")] = None, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData  : dict       = ActiveRecord.setdefault("DetailData", {})
    Spellcasting: dict       = DetailData.setdefault("Spellcasting", {})
    SlotsList   : list[dict] = Spellcasting.setdefault("SpellSlots", [])
    if not SlotsList:
        await Context.respond("This character has no spell slots recorded.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    if (Level is not None):
        TargetSlot: Typing.Optional[dict] = next((Slot for Slot in SlotsList if (int(Slot.get("Level", 0)) == Level)), None)
        if (TargetSlot is None):
            await Context.respond(f"No Level {Level} spell slots found.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        Change   : int = Delta if (Delta is not None) else -1
        Total    : int = int(TargetSlot.get("TotalSlots", 0))
        Available: int = int(TargetSlot.get("AvailableSlots", Total))
        TargetSlot["AvailableSlots"] = max(0, min(Total, Available + Change))
        await StateService.SaveStateToPlatformAsync(ActiveRecord)

    Lines: list[str]    = [f"**Level {Slot.get("Level")}:** {Slot.get("AvailableSlots", Slot.get("TotalSlots", 0))}/{Slot.get("TotalSlots", 0)}" for Slot in SlotsList if (int(Slot.get("TotalSlots", 0)) > 0)]
    Embed: Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Spell Slots", description = "\n".join(Lines), color = Hikari.Color.from_int(COLOR_TRACKING_EMBED))
    Embed.set_footer(text = "Boffn │ Resource Tracking")
    await Context.respond(embed = Embed)

@GameGroup.include
@Arc.slash_subcommand("sr", "Take a short rest (optionally spend hit dice to heal).")
async def ShortRestCommand(Context: Arc.GatewayContext, DiceToSpend: Arc.Option[int, Arc.IntParams("Number of hit dice to spend healing.", name = "dice", min = 0)] = 0, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData: dict      = ActiveRecord.setdefault("DetailData", {})
    Notes     : list[str] = []
    if (DiceToSpend > 0):
        _, _, ConMod = StateService.GetAbilityModifier(DetailData, "Constitution")
        HitDiceData  : dict = DetailData.setdefault("HitDice", {})
        DieSize      : int  = int(HitDiceData.get("DieSize", 8))
        Available    : int  = int(HitDiceData.get("Available", DetailData.get("TotalLevel", 1)))
        Spent        : int  = min(DiceToSpend, Available)
        TotalHealed  : int  = 0
        RollsText    : list[str] = []
        for _ in range(Spent):
            Outcome: Dice.RollOutcome = DiceRoller.EvaluateRoll(f"1d{DieSize}{"+" if (ConMod >= 0) else ""}{ConMod}")
            Healed : int              = max(0, Outcome.Total)
            TotalHealed              += Healed
            RollsText.append(f"{Outcome.Breakdown} = **{Healed}**")

        HitDiceData["Available"] = max(0, Available - Spent)
        HPData     : dict = DetailData.setdefault("HitPoints", {"CurrentHitPoints": 0, "MaxHitPoints": 10})
        MaxHP      : int  = int(HPData.get("MaxHitPoints", 10))
        CurrentHP  : int  = int(HPData.get("CurrentHitPoints", 0))
        HPData["CurrentHitPoints"] = min(MaxHP, CurrentHP + TotalHealed)
        Notes.append(f"Spent **{Spent}** hit dice ({HitDiceData["Available"]} remaining), healed **{TotalHealed} HP**:\n" + "\n".join(RollsText))

    await StateService.SaveStateToPlatformAsync(ActiveRecord)
    DescriptionText: str          = "\n\n".join(Notes) if Notes else "Completed a short rest."
    Embed          : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Short Rest", description = DescriptionText, color = Hikari.Color.from_int(COLOR_SUCCESS_EMBED))
    Embed.set_footer(text = "Boffn │ Rest Manager")
    await Context.respond(embed = Embed)

@GameGroup.include
@Arc.slash_subcommand("lr", "Take a long rest (restore HP, spell slots, and half hit dice).")
async def LongRestCommand(Context: Arc.GatewayContext, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData: dict = ActiveRecord.setdefault("DetailData", {})
    HPData    : dict = DetailData.setdefault("HitPoints", {"CurrentHitPoints": 10, "MaxHitPoints": 10, "TemporaryHitPoints": 0})
    HPData["CurrentHitPoints"]   = int(HPData.get("MaxHitPoints", 10))
    HPData["TemporaryHitPoints"] = 0

    for Slot in DetailData.get("Spellcasting", {}).get("SpellSlots", []):
        Slot["AvailableSlots"] = int(Slot.get("TotalSlots", 0))

    DeathSaves: dict = DetailData.setdefault("DeathSaves", {"Successes": 0, "Failures": 0})
    DeathSaves["Successes"] = 0
    DeathSaves["Failures"]  = 0

    TotalLevel : int  = int(DetailData.get("TotalLevel", 1))
    HitDiceData: dict = DetailData.setdefault("HitDice", {"DieSize": 8, "Available": TotalLevel, "Total": TotalLevel})
    MaxDice    : int  = int(HitDiceData.get("Total", TotalLevel))
    CurDice    : int  = int(HitDiceData.get("Available", MaxDice))
    HitDiceData["Available"] = min(MaxDice, CurDice + max(1, MaxDice // 2))

    await StateService.SaveStateToPlatformAsync(ActiveRecord)
    Embed: Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Long Rest", description = f"Restored HP to **{HPData["CurrentHitPoints"]}/{HPData["MaxHitPoints"]}**, refreshed all spell slots, and recovered hit dice (**{HitDiceData["Available"]}/{MaxDice}**).", color = Hikari.Color.from_int(COLOR_SUCCESS_EMBED))
    Embed.set_footer(text = "Boffn │ Rest Manager")
    await Context.respond(embed = Embed)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
