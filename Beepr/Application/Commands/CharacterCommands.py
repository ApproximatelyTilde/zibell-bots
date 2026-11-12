import typing                                as Typing
import arc                                   as Arc
import hikari                                as Hikari
import miru                                  as Miru
import Common.Services.TargetResolverService as TargetResolver
import Beepr.Services.MGT2EPlatformClient    as MGT2EPlatform
import Beepr.Services.MGT2EStateService      as MGT2EState

COLOR_MGT2E_EMBED: int = 0x005E5E
COLOR_ERROR_EMBED: int = 0xA60000

Plugin        : Arc.GatewayPlugin = Arc.GatewayPlugin("BeeprCharacterCommands")
CharacterGroup: Arc.SlashGroup    = Plugin.include_slash_group("character", "Manage Mongoose Traveller characters.")
CompanionGroup: Arc.SlashGroup    = Plugin.include_slash_group("companion", "Manage companions and vehicles.")

def BuildSheetLinkComponents(PlatformURL: str) -> list[Hikari.api.ComponentBuilder]:
    Row: Hikari.api.MessageActionRowBuilder = Hikari.impl.MessageActionRowBuilder()
    Row.add_link_button(PlatformURL, label = "Open on Platform")
    return [Row]

@CharacterGroup.include
@Arc.slash_subcommand("list", "List your Mongoose Traveller characters.")
async def ListCharacters(Context: Arc.GatewayContext, Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    AllOwned : list[dict[str, Typing.Any]] = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "MGT2E")
    MGT2EList: list[dict[str, Typing.Any]] = [Record for Record in AllOwned if (Record.get("GameSystem") == "MGT2E") and (str(Record.get("EntityType", "Character")) == "Character")]
    if not MGT2EList:
        await Context.respond("You have no Mongoose Traveller characters yet. Use `/import` to add one.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActiveID: Typing.Optional[str] = StateService.GetActiveCharacterID(Context.author.id, Context.channel_id)
    Lines   : list[str]            = [f"{"➔ " if (str(Record.get("ID")) == ActiveID) else "• "}**{Record.get("Name", "Traveller")}** (`{str(Record.get("ID", ""))[:8]}`)" for Record in MGT2EList]
    Embed   : Hikari.Embed         = Hikari.Embed(title = "Your Mongoose Traveller Characters", description = "\n".join(Lines)[:4000], color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
    Embed.set_footer(text = "Beepr │ Character Roster")
    await Context.respond(embed = Embed)

@CharacterGroup.include
@Arc.slash_subcommand("select", "Select your active Mongoose Traveller character.")
async def SelectCharacter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Character name or ID.", name = "name")], Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    AllOwned  : list[dict[str, Typing.Any]] = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "MGT2E")
    Candidates: list[dict[str, Typing.Any]] = [Record for Record in AllOwned if (Record.get("GameSystem") == "MGT2E") and (str(Record.get("EntityType", "Character")) == "Character")]
    QueryLower: str                         = Name.strip().lower()
    Match     : Typing.Optional[dict[str, Typing.Any]] = next((Record for Record in Candidates if (str(Record.get("Name", "")).lower() == QueryLower) or (str(Record.get("ID", "")).lower().startswith(QueryLower))), None)
    if (Match is None):
        Match = next((Record for Record in Candidates if (QueryLower in str(Record.get("Name", "")).lower())), None)

    if (Match is None):
        await Context.respond(f"No Mongoose Traveller character matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    StateService.SetActiveCharacter(Context.author.id, Context.channel_id, str(Match["ID"]))
    StateService.CharacterCache[str(Match["ID"])] = Match
    await Context.respond(f"Active character set to **{Match.get("Name", "Traveller")}**.")

@CharacterGroup.include
@Arc.slash_subcommand("delete", "Clear your active Mongoose Traveller character selection.")
async def DeleteCharacterSelection(Context: Arc.GatewayContext, StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    StateService.ClearActiveCharacter(Context.author.id, Context.channel_id)
    await Context.respond("Cleared your active Mongoose Traveller character selection in this channel.")

@CharacterGroup.include
@Arc.slash_subcommand("sheet", "View your active Mongoose Traveller character sheet.")
async def SheetCharacter(Context: Arc.GatewayContext, Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    PlatformURL: str          = Platform.BuildCharacterSheetURL(str(ActiveRecord.get("ID", "")), CharacterRecord = ActiveRecord)
    SheetEmbed : Hikari.Embed = StateService.FormatSheetEmbed(ActiveRecord, PlatformURL = PlatformURL)
    await Context.respond(embed = SheetEmbed, components = BuildSheetLinkComponents(PlatformURL))

@CharacterGroup.include
@Arc.slash_subcommand("status", "Check your active Traveller's physical characteristics and armor.")
async def StatusCharacter(Context: Arc.GatewayContext, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData     : dict       = ActiveRecord.get("DetailData", {})
    Characteristics: dict       = DetailData.get("Characteristics", {})
    ArmorData      : Typing.Any = DetailData.get("Armor", {})
    ArmorProtection: int        = int(ArmorData.get("Protection", 0)) if isinstance(ArmorData, dict) else int(ArmorData or 0)
    Lines          : list[str]  = []
    for ShortCode, FullName in [("STR", "Strength"), ("DEX", "Dexterity"), ("END", "Endurance"), ("INT", "Intelligence"), ("EDU", "Education"), ("SOC", "SocialStanding")]:
        ScoreValue   : int = int(Characteristics.get(FullName, 7))
        ModifierValue: int = StateService.CalculateCharacteristicModifier(ScoreValue)
        Lines.append(f"**{ShortCode}**: {ScoreValue} (`{"+" if (ModifierValue >= 0) else ""}{ModifierValue}`)")

    Embed: Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Traveller")} — Status", description = " • ".join(Lines[:3]) + "\n" + " • ".join(Lines[3:]) + f"\n**Armor Protection:** {ArmorProtection}", color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
    Embed.set_footer(text = "Beepr │ Character Status")
    await Context.respond(embed = Embed)

@CharacterGroup.include
@Arc.slash_subcommand("inventory", "Display your active Traveller's inventory.")
async def InventoryCharacter(Context: Arc.GatewayContext, Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData   : dict      = ActiveRecord.get("DetailData", {})
    InventoryList: list      = list(DetailData.get("Inventory", []))
    PlatformURL  : str       = Platform.BuildCharacterSheetURL(str(ActiveRecord.get("ID", "")), CharacterRecord = ActiveRecord)
    BodyText     : str       = "\n".join(f"• {Item}" for Item in InventoryList) if InventoryList else "No items recorded in inventory."
    Embed        : Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Traveller")} — Inventory", description = BodyText[:4000], url = PlatformURL, color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
    Embed.set_footer(text = "Beepr │ Character Inventory")
    await Context.respond(embed = Embed, components = BuildSheetLinkComponents(PlatformURL))

@CharacterGroup.include
@Arc.slash_subcommand("currency", "View or adjust your active Traveller's Credits (Cr).")
async def CurrencyCharacter(Context: Arc.GatewayContext, Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional Credits change (positive or negative).", name = "delta")] = None, StateService: MGT2EState.MGT2EStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a Mongoose Traveller character with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    DetailData        : dict = ActiveRecord.setdefault("DetailData", {})
    CurrencyDictionary: dict = DetailData.setdefault("Currency", {})
    CurrentCredits    : int  = int(CurrencyDictionary.get("Credits", 0))
    if (Delta is not None):
        NewCredits                    = max(0, CurrentCredits + Delta)
        CurrencyDictionary["Credits"] = NewCredits
        await StateService.SaveStateToPlatformAsync(ActiveRecord)
        DescriptionText: str = f"Updated balance: **Cr {CurrentCredits:,}** ➔ **Cr {NewCredits:,}** (`{Delta:+,}`)"

    else:
        DescriptionText = f"Current balance: **Cr {CurrentCredits:,}**"

    Embed: Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Traveller")} — Credits", description = DescriptionText, color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
    Embed.set_footer(text = "Beepr │ Character Currency")
    await Context.respond(embed = Embed)

@Plugin.include
@Arc.slash_command("import", "Import a Mongoose Traveller character from a supported URL.")
async def ImportCommand(Context: Arc.GatewayContext, Url: Arc.Option[str, Arc.StrParams("Character URL to import.", name = "url")], Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    CleanedURL: str = Url.strip()
    try:
        ImportedRecord: dict[str, Typing.Any] = await Platform.ImportCharacter(CleanedURL, str(Context.author.id))
        CharacterID   : str                   = str(ImportedRecord.get("ID", ""))
        CharacterName : str                   = str(ImportedRecord.get("Name", "Traveller"))
        if CharacterID:
            StateService.CharacterCache[CharacterID] = ImportedRecord
            StateService.SetActiveCharacter(Context.author.id, Context.channel_id, CharacterID)

        PlatformURL : str          = Platform.BuildCharacterSheetURL(CharacterID, CharacterRecord = ImportedRecord)
        SuccessEmbed: Hikari.Embed = Hikari.Embed(title = f"Mongoose Traveller Character Imported: {CharacterName}", description = f"Imported from `{CleanedURL}`\nSet as your active character in this channel.", url = PlatformURL, color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
        await Context.respond(embed = SuccessEmbed, components = BuildSheetLinkComponents(PlatformURL))

    except Exception as ImportError:
        ErrorEmbed: Hikari.Embed = Hikari.Embed(title = "Character Import Failed", description = f"Could not import Mongoose Traveller character from `{CleanedURL}`.\n\n**Error:** {str(ImportError)}", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)

@CompanionGroup.include
@Arc.slash_subcommand("list", "List your companions and vehicles.")
async def ListCompanions(Context: Arc.GatewayContext, Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject()) -> None:
    AllOwned : list[dict[str, Typing.Any]] = await Platform.FetchCharactersByDiscordID(str(Context.author.id), GameSystem = "MGT2E")
    CompList : list[dict[str, Typing.Any]] = [Record for Record in AllOwned if (Record.get("GameSystem") == "MGT2E") and (str(Record.get("EntityType", "Character")) in ("Companion", "Vehicle"))]
    if not CompList:
        await Context.respond("No companions or vehicles found for your account.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Lines: list[str]    = [f"• **{Record.get("Name", "Entity")}** ({Record.get("EntityType")})" for Record in CompList]
    Embed: Hikari.Embed = Hikari.Embed(title = "Companions & Vehicles", description = "\n".join(Lines)[:4000], color = Hikari.Color.from_int(COLOR_MGT2E_EMBED))
    await Context.respond(embed = Embed)

@CompanionGroup.include
@Arc.slash_subcommand("select", "Switch active entity to a companion or vehicle.")
async def SelectCompanion(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    StateService.SetActiveCharacter(Context.author.id, Context.channel_id, str(FoundRecord["ID"]))
    StateService.CharacterCache[str(FoundRecord["ID"])] = FoundRecord
    await Context.respond(f"Active entity set to **{FoundRecord.get("Name", "Entity")}** ({FoundRecord.get("EntityType", "Companion")}).")

@CompanionGroup.include
@Arc.slash_subcommand("sheet", "View a companion or vehicle sheet.")
async def CompanionSheet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    PlatformURL: str          = Platform.BuildCharacterSheetURL(str(FoundRecord.get("ID", "")), CharacterRecord = FoundRecord)
    SheetEmbed : Hikari.Embed = StateService.FormatSheetEmbed(FoundRecord, PlatformURL = PlatformURL)
    await Context.respond(embed = SheetEmbed, components = BuildSheetLinkComponents(PlatformURL))

@CompanionGroup.include
@Arc.slash_subcommand("transfer", "Transfer a companion or vehicle to another user or character.")
async def TransferCompanion(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Companion or vehicle name.", name = "name")], TargetUser: Arc.Option[Hikari.User, Arc.UserParams("Discord user receiving ownership.", name = "target-user")], Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), StateService: MGT2EState.MGT2EStateService = Arc.inject()) -> None:
    FoundRecord: Typing.Optional[dict[str, Typing.Any]] = await StateService.ResolveCompanionOrVehicle(Context.author.id, Context.channel_id, Name)
    if (FoundRecord is None):
        await Context.respond(f"No companion or vehicle matched `{Name}`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Payload: dict[str, Typing.Any] = {
        "TargetDiscordID": str(TargetUser.id)
    }
    await Platform.TransferCharacterEntity(str(FoundRecord["ID"]), Payload)
    await Context.respond(f"Transferred **{FoundRecord.get("Name", "Entity")}** to {TargetUser.mention}.")

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
