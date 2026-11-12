import typing                                       as Typing
import arc                                          as Arc
import hikari                                       as Hikari
import Common.Application.Commands.SystemCommands   as SystemCommands
import Common.Services.TargetResolverService        as TargetResolver
import Boffn.Services.CharacterStateService         as CharacterState
import Boffn.Services.DND5EPlatformClient           as DND5EPlatform

COLOR_DND5E_EMBED: int = 0x0030A6
COLOR_ERROR_EMBED: int = 0xA60000

Plugin            : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnCharacterCommands")
CharacterGroup    : Arc.SlashGroup    = Plugin.include_slash_group("character", "Manage Dungeons & Dragons characters.")
CompanionGroup    : Arc.SlashGroup    = Plugin.include_slash_group("companion", "Manage companions and vehicles.")
CharSettingsSub   : Arc.SlashSubGroup = SystemCommands.SettingsGroup.children["character"] if ("character" in SystemCommands.SettingsGroup.children) else SystemCommands.SettingsGroup.include_subgroup("character", "Configure character preferences.")

def BuildSheetLinkComponents(PlatformURL: str) -> list[Hikari.api.ComponentBuilder]:
    Row: Hikari.api.MessageActionRowBuilder = Hikari.impl.MessageActionRowBuilder()
    Row.add_link_button(PlatformURL, label = "Open on Platform")
    return [Row]

@CharacterGroup.include
@Arc.slash_subcommand("list", "List your Dungeons & Dragons characters.")
async def ListCharacters(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    AllOwned : list[dict[str, Typing.Any]] = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "DND5E")
    DND5EList: list[dict[str, Typing.Any]] = [Record for Record in AllOwned if (Record.get("GameSystem") == "DND5E") and (str(Record.get("EntityType", "Character")) == "Character")]
    if not DND5EList:
        await Context.respond("You have no Dungeons & Dragons characters yet. Use `/import` to add one.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActiveID: Typing.Optional[str] = StateService.GetActiveCharacterID(Context.author.id, Context.channel_id)
    Lines   : list[str]            = [f"{"➔ " if (str(Record.get("ID")) == ActiveID) else "• "}**{Record.get("Name", "Hero")}** (`{str(Record.get("ID", ""))[:8]}`)" for Record in DND5EList]
    Embed   : Hikari.Embed         = Hikari.Embed(title = "Your Dungeons & Dragons Characters", description = "\n".join(Lines)[:4000], color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
    Embed.set_footer(text = "Boffn │ Character Roster")
    await Context.respond(embed = Embed)

@CharacterGroup.include
@Arc.slash_subcommand("select", "Select your active Dungeons & Dragons character.")
async def SelectCharacter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Character name or ID.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    AllOwned  : list[dict[str, Typing.Any]]           = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "DND5E")
    Candidates: list[dict[str, Typing.Any]]           = [Record for Record in AllOwned if (Record.get("GameSystem") == "DND5E") and (str(Record.get("EntityType", "Character")) == "Character")]
    QueryLower: str                                   = Name.strip().lower()
    Match     : Typing.Optional[dict[str, Typing.Any]] = next((Record for Record in Candidates if (str(Record.get("Name", "")).lower() == QueryLower) or (str(Record.get("ID", "")).lower().startswith(QueryLower))), None)
    if (Match is None):
        Match = next((Record for Record in Candidates if (QueryLower in str(Record.get("Name", "")).lower())), None)

    if (Match is None):
        await Context.respond(f"No Dungeons & Dragons character matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    StateService.SetActiveCharacter(Context.author.id, Context.channel_id, str(Match["ID"]))
    StateService.CharacterCache[str(Match["ID"])] = Match
    await Context.respond(f"Active character set to **{Match.get("Name", "Hero")}**.")

@CharacterGroup.include
@Arc.slash_subcommand("delete", "Clear your active character selection in this channel.")
async def DeleteCharacterSelection(Context: Arc.GatewayContext, StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    StateService.ClearActiveCharacter(Context.author.id, Context.channel_id)
    await Context.respond("Cleared your active Dungeons & Dragons character selection in this channel.")

async def SendActiveCharacterSheet(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient, StateService: CharacterState.CharacterStateService, Resolver: TargetResolver.TargetResolverService) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    PlatformURL: str          = Platform.BuildCharacterSheetURL(str(ActiveRecord.get("ID", "")), CharacterRecord = ActiveRecord)
    SheetEmbed : Hikari.Embed = StateService.FormatSheetEmbed(ActiveRecord, PlatformURL = PlatformURL)
    await Context.respond(embed = SheetEmbed, components = BuildSheetLinkComponents(PlatformURL))

@CharacterGroup.include
@Arc.slash_subcommand("sheet", "View your active character sheet.")
async def SheetCharacter(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    await SendActiveCharacterSheet(Context, Platform, StateService, Resolver)

@Plugin.include
@Arc.slash_command("sheet", "View your active character sheet.")
async def TopLevelSheetCommand(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    await SendActiveCharacterSheet(Context, Platform, StateService, Resolver)

@CharacterGroup.include
@Arc.slash_subcommand("status", "View quick HP, AC, and spell slot status for your active character.")
async def StatusCharacter(Context: Arc.GatewayContext, Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData: dict = ActiveRecord.get("DetailData", {})
    HPData    : dict = DetailData.get("HitPoints", {})
    CurHP     : int  = int(HPData.get("CurrentHitPoints", 10))
    MaxHP     : int  = int(HPData.get("MaxHitPoints", 10))
    TempHP    : int  = int(HPData.get("TemporaryHitPoints", 0))
    ACData    : dict = DetailData.get("ArmorClass", {})
    TotalAC   : int  = int(ACData.get("TotalArmorClass", 10)) if isinstance(ACData, dict) else int(ACData or 10)
    TempText  : str  = f" (+{TempHP} temp)" if (TempHP > 0) else ""
    Embed     : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Status", description = f"**HP:** {CurHP}/{MaxHP}{TempText} • **AC:** {TotalAC}", color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
    Embed.set_footer(text = "Boffn │ Character Status")
    await Context.respond(embed = Embed)

@CharacterGroup.include
@Arc.slash_subcommand("inventory", "Display your active character's inventory.")
async def InventoryCharacter(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData   : dict = ActiveRecord.get("DetailData", {})
    InventoryList: list = list(DetailData.get("Inventory", DetailData.get("Equipment", [])))
    Lines        : list[str] = []
    for Entry in InventoryList[:40]:
        if isinstance(Entry, dict):
            Qty : int = int(Entry.get("Quantity", 1))
            Name: str = str(Entry.get("Name", "Item"))
            Lines.append(f"• {Name} (x{Qty})" if (Qty > 1) else f"• {Name}")

        else:
            Lines.append(f"• {Entry}")

    PlatformURL: str          = Platform.BuildCharacterSheetURL(str(ActiveRecord.get("ID", "")), CharacterRecord = ActiveRecord)
    BodyText   : str          = "\n".join(Lines) if Lines else "No items recorded in inventory."
    Embed      : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Inventory", description = BodyText[:4000], url = PlatformURL, color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
    Embed.set_footer(text = "Boffn │ Character Inventory")
    await Context.respond(embed = Embed, components = BuildSheetLinkComponents(PlatformURL))

@CharacterGroup.include
@Arc.slash_subcommand("currency", "View or adjust your active character's currency pouch.")
async def CurrencyCharacter(Context: Arc.GatewayContext, Coin: Arc.Option[str, Arc.StrParams("Coin denomination.", name = "coin", choices = ["GP", "SP", "CP", "EP", "PP"])] = "GP", Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional coin change (positive or negative).", name = "delta")] = None, StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Dungeons & Dragons character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData        : dict = ActiveRecord.setdefault("DetailData", {})
    CurrencyDictionary: dict = DetailData.setdefault("Currency", {"CP": 0, "SP": 0, "EP": 0, "GP": 0, "PP": 0})
    if (Delta is not None):
        CurrentAmount: int       = int(CurrencyDictionary.get(Coin, 0))
        CurrencyDictionary[Coin] = max(0, CurrentAmount + Delta)
        await StateService.SaveStateToPlatformAsync(ActiveRecord)

    SummaryParts: list[str]    = [f"**{Denom}:** {int(CurrencyDictionary.get(Denom, 0)):,}" for Denom in ("PP", "GP", "EP", "SP", "CP")]
    Embed       : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Currency", description = " • ".join(SummaryParts), color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
    Embed.set_footer(text = "Boffn │ Character Currency")
    await Context.respond(embed = Embed)

@Plugin.include
@Arc.slash_command("import", "Import a character from D&D Beyond, Dicecloud v1, or Dicecloud v2.")
async def ImportCommand(Context: Arc.GatewayContext, Url: Arc.Option[str, Arc.StrParams("Character URL to import.", name = "url")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    CleanedURL: str = Url.strip()
    try:
        ImportedRecord: dict[str, Typing.Any] = await Platform.ImportCharacter(CleanedURL, str(Context.author.id))
        CharacterID   : str                   = str(ImportedRecord.get("ID", ""))
        CharacterName : str                   = str(ImportedRecord.get("Name", "Hero"))
        if CharacterID:
            StateService.CharacterCache[CharacterID] = ImportedRecord
            StateService.SetActiveCharacter(Context.author.id, Context.channel_id, CharacterID)

        PlatformURL : str          = Platform.BuildCharacterSheetURL(CharacterID, CharacterRecord = ImportedRecord)
        SuccessEmbed: Hikari.Embed = Hikari.Embed(title = f"Character Imported: {CharacterName}", description = f"Imported from `{CleanedURL}`\nSet as your active character in this channel.", url = PlatformURL, color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
        await Context.respond(embed = SuccessEmbed, components = BuildSheetLinkComponents(PlatformURL))

    except Exception as ImportError:
        ErrorEmbed: Hikari.Embed = Hikari.Embed(title = "Character Import Failed", description = f"Could not import character from `{CleanedURL}`.\n\n**Error:** {str(ImportError)}", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)

@CharSettingsSub.include
@Arc.slash_subcommand("dice", "Set preferred dice display style for your active character.")
async def SetDicePreference(Context: Arc.GatewayContext, Style: Arc.Option[str, Arc.StrParams("Display style.", name = "style", choices = ["Compact", "Verbose"])], StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActiveRecord.setdefault("DetailData", {}).setdefault("Settings", {})["DiceDisplay"] = Style
    await StateService.SaveStateToPlatformAsync(ActiveRecord)
    await Context.respond(f"Updated dice display preference to **`{Style}`**.")

@CharSettingsSub.include
@Arc.slash_subcommand("counter-display", "Set preferred custom counter display style.")
async def SetCounterDisplayPreference(Context: Arc.GatewayContext, Style: Arc.Option[str, Arc.StrParams("Display style.", name = "style", choices = ["Bubble", "Number", "Hex", "Square"])], StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActiveRecord.setdefault("DetailData", {}).setdefault("Settings", {})["CounterDisplay"] = Style
    await StateService.SaveStateToPlatformAsync(ActiveRecord)
    await Context.respond(f"Updated counter display style to **`{Style}`**.")

@CompanionGroup.include
@Arc.slash_subcommand("list", "List your companions and vehicles.")
async def ListCompanions(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    AllOwned: list[dict[str, Typing.Any]] = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "DND5E")
    CompList: list[dict[str, Typing.Any]] = [Record for Record in AllOwned if (Record.get("GameSystem") == "DND5E") and (str(Record.get("EntityType", "Character")) in ("Companion", "Vehicle"))]
    if not CompList:
        await Context.respond("No companions or vehicles found for your account.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Lines: list[str]    = [f"• **{Record.get("Name", "Entity")}** ({Record.get("EntityType")})" for Record in CompList]
    Embed: Hikari.Embed = Hikari.Embed(title = "Companions & Vehicles", description = "\n".join(Lines)[:4000], color = Hikari.Color.from_int(COLOR_DND5E_EMBED))
    await Context.respond(embed = Embed)

@CompanionGroup.include
@Arc.slash_subcommand("select", "Switch active entity to a companion or vehicle.")
async def SelectCompanion(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    StateService.SetActiveCharacter(Context.author.id, Context.channel_id, str(FoundRecord["ID"]))
    StateService.CharacterCache[str(FoundRecord["ID"])] = FoundRecord
    await Context.respond(f"Active entity set to **{FoundRecord.get("Name", "Entity")}** ({FoundRecord.get("EntityType", "Companion")}).")

@CompanionGroup.include
@Arc.slash_subcommand("sheet", "View a companion or vehicle sheet.")
async def CompanionSheet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    PlatformURL: str          = Platform.BuildCharacterSheetURL(str(FoundRecord.get("ID", "")), CharacterRecord = FoundRecord)
    SheetEmbed : Hikari.Embed = StateService.FormatSheetEmbed(FoundRecord, PlatformURL = PlatformURL)
    await Context.respond(embed = SheetEmbed, components = BuildSheetLinkComponents(PlatformURL))

@CompanionGroup.include
@Arc.slash_subcommand("transfer", "Transfer a companion or vehicle to another user.")
async def TransferCompanion(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], TargetUser: Arc.Option[Hikari.User, Arc.UserParams("Discord user receiving ownership.", name = "target-user")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.TransferCharacterEntity(str(FoundRecord["ID"]), {"TargetDiscordID": str(TargetUser.id)})
    await Context.respond(f"Transferred **{FoundRecord.get("Name", "Entity")}** to {TargetUser.mention}.")

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
