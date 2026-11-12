import typing                                           as Typing
import arc                                              as Arc
import hikari                                           as Hikari
import miru                                             as Miru
import Common.Services.DiceService                      as Dice
import Common.Services.EncounterManagerService          as EncounterManager
import Common.Services.TargetResolverService            as TargetResolver
import Boffn.Services.Automation.AutomationEngine       as AutomationEngine
import Boffn.Services.Automation.Validation.JSONCParser as JSONCParser
import Boffn.Services.CharacterStateService             as CharacterState
import Boffn.Services.DND5EPlatformClient               as DND5EPlatform

COLOR_ACTION_EMBED : int = 0x0030A6
COLOR_SUCCESS_EMBED: int = 0x005E00
COLOR_ERROR_EMBED  : int = 0xA60000

Plugin     : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnActionCommands")
ActionGroup: Arc.SlashGroup    = Plugin.include_slash_group("action", "Manage and run custom character actions.")

class ActionImportModal(Miru.Modal):
    def __init__(self, CharacterID: str, Platform: DND5EPlatform.DND5EPlatformClient) -> None:
        super().__init__(title = "Import Action (JSON / JSONC)")
        self.CharacterID: str                               = CharacterID
        self.Platform   : DND5EPlatform.DND5EPlatformClient = Platform
        self.PayloadInput: Miru.TextInput = Miru.TextInput(label = "Action JSONC Definition", style = Hikari.TextInputStyle.PARAGRAPH, required = True, max_length = 4000)
        self.add_item(self.PayloadInput)

    async def callback(self, Context: Miru.ModalContext) -> None:
        RawText: str = self.PayloadInput.value or ""
        try:
            ParsedData: dict[str, Typing.Any] = JSONCParser.ParseJSONC(RawText)
            Created   : dict[str, Typing.Any] = await self.Platform.CreateCharacterAction(self.CharacterID, ParsedData)
            await Context.respond(f"Imported action **{Created.get("Name", ParsedData.get("name", "Action"))}**.", flags = Hikari.MessageFlag.EPHEMERAL)

        except Exception as ImportError:
            await Context.respond(f"Failed to import action: {str(ImportError)}", flags = Hikari.MessageFlag.EPHEMERAL)

async def ExecuteNamedAction(Context: Arc.GatewayContext, ActionName: str, Target: Typing.Optional[str], Advantage: str, Bonus: int, Platform: DND5EPlatform.DND5EPlatformClient, Resolver: TargetResolver.TargetResolverService, Encounters: EncounterManager.EncounterManagerService, DiceRoller: Dice.DiceRollerService) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CharacterID  : str                         = str(ActiveRecord.get("ID", ""))
    CharacterName: str                         = str(ActiveRecord.get("Name", "Hero"))
    ActionsList  : list[dict[str, Typing.Any]] = await Platform.FetchCharacterActions(CharacterID)
    QueryLower   : str                         = ActionName.strip().lower()
    Matched      : Typing.Optional[dict[str, Typing.Any]] = next((Entry for Entry in ActionsList if (str(Entry.get("Name", Entry.get("name", ""))).lower() == QueryLower)), None)
    if (Matched is None):
        Matched = next((Entry for Entry in ActionsList if (QueryLower in str(Entry.get("Name", Entry.get("name", ""))).lower())), None)

    if (Matched is None):
        await Context.respond(f"No action matching `{ActionName}` found on **{CharacterName}**.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await Encounters.GetOrLoadEncounterAsync(Context.channel_id)
    Targets  : list[EncounterManager.CombatantEntry]             = []
    if Target and Target.strip():
        Found: Typing.Optional[TargetResolver.ResolvedTarget] = await Resolver.ResolveSingleTarget(Target.strip(), Context.channel_id, Encounter = Encounter)
        if (Found is not None) and (Found.Combatant is not None):
            Targets.append(Found.Combatant)

    Engine : AutomationEngine.AutomationEngine = AutomationEngine.AutomationEngine(DiceRoller = DiceRoller)
    Summary: Typing.Any                        = Engine.ExecuteAction(Matched, Targets = Targets, Advantage = (1 if (Advantage == "Advantage") else (-1 if (Advantage == "Disadvantage") else 0)), Bonus = Bonus) if hasattr(Engine, "ExecuteAction") else None
    Embed  : Hikari.Embed                      = Hikari.Embed(title = f"{CharacterName}: {Matched.get("Name", Matched.get("name", ActionName))}", description = str(Summary) if (Summary is not None) else f"Executed **{ActionName}**.", color = Hikari.Color.from_int(COLOR_ACTION_EMBED))
    if Targets:
        await Encounters.SaveEncounterAsync(Context.channel_id)
        Embed.set_footer(text = f"Boffn │ Target: {Targets[0].Name}")

    else:
        Embed.set_footer(text = "Boffn │ Action Execution")

    await Context.respond(embed = Embed)

@Plugin.include
@Arc.slash_command("attack", "Execute an attack action with your active character.")
async def AttackCommand(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Attack or weapon name.", name = "name")], Target: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional target combatant or @mention.", name = "target")] = None, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Bonus: Arc.Option[int, Arc.IntParams("Situational attack bonus.", name = "bonus")] = 0, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    await ExecuteNamedAction(Context, Name, Target, Advantage, Bonus, Platform, Resolver, Encounters, DiceRoller)

@Plugin.include
@Arc.slash_command("cast", "Cast a spell with your active character.")
async def CastCommand(Context: Arc.GatewayContext, Spell: Arc.Option[str, Arc.StrParams("Spell name.", name = "spell")], Target: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional target combatant or @mention.", name = "target")] = None, Level: Arc.Option[Typing.Optional[int], Arc.IntParams("Optional cast level.", name = "level", min = 0, max = 9)] = None, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Bonus: Arc.Option[int, Arc.IntParams("Situational modifier.", name = "bonus")] = 0, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), StateService: CharacterState.CharacterStateService = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), Encounters: EncounterManager.EncounterManagerService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first with `/character select`.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    if (Level is not None) and (Level > 0):
        SlotsList: list[dict] = ActiveRecord.setdefault("DetailData", {}).setdefault("Spellcasting", {}).setdefault("SpellSlots", [])
        TargetSlot: Typing.Optional[dict] = next((Slot for Slot in SlotsList if (int(Slot.get("Level", 0)) == Level)), None)
        if (TargetSlot is not None) and (int(TargetSlot.get("AvailableSlots", 0)) > 0):
            TargetSlot["AvailableSlots"] = int(TargetSlot["AvailableSlots"]) - 1
            await StateService.SaveStateToPlatformAsync(ActiveRecord)

    await ExecuteNamedAction(Context, Spell, Target, Advantage, Bonus, Platform, Resolver, Encounters, DiceRoller)

@ActionGroup.include
@Arc.slash_subcommand("list", "List custom actions on your active character.")
async def ListActions(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActionsList: list[dict[str, Typing.Any]] = await Platform.FetchCharacterActions(str(ActiveRecord.get("ID", "")))
    if not ActionsList:
        await Context.respond("No custom actions found on this character.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Lines: list[str]    = [f"• **{Entry.get("Name", Entry.get("name", "Action"))}**" for Entry in ActionsList[:40]]
    Embed: Hikari.Embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Actions", description = "\n".join(Lines), color = Hikari.Color.from_int(COLOR_ACTION_EMBED))
    await Context.respond(embed = Embed)

@ActionGroup.include
@Arc.slash_subcommand("show", "Show details for a custom action.")
async def ShowAction(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Action name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ActionsList: list[dict[str, Typing.Any]] = await Platform.FetchCharacterActions(str(ActiveRecord.get("ID", "")))
    Match      : Typing.Optional[dict[str, Typing.Any]] = next((Entry for Entry in ActionsList if (Name.strip().lower() in str(Entry.get("Name", Entry.get("name", ""))).lower())), None)
    if (Match is None):
        await Context.respond(f"Action `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Embed: Hikari.Embed = Hikari.Embed(title = str(Match.get("Name", Match.get("name", Name))), description = str(Match.get("Description", Match.get("description", "No description.")))[:4000], color = Hikari.Color.from_int(COLOR_ACTION_EMBED))
    await Context.respond(embed = Embed)

@ActionGroup.include
@Arc.slash_subcommand("delete", "Delete a custom action.")
async def DeleteAction(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Action name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CharacterID: str                         = str(ActiveRecord.get("ID", ""))
    ActionsList: list[dict[str, Typing.Any]] = await Platform.FetchCharacterActions(CharacterID)
    Match      : Typing.Optional[dict[str, Typing.Any]] = next((Entry for Entry in ActionsList if (Name.strip().lower() == str(Entry.get("Name", Entry.get("name", ""))).lower())), None)
    if (Match is None):
        await Context.respond(f"Action `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.DeleteCharacterAction(CharacterID, str(Match.get("ID", "")))
    await Context.respond(f"Deleted action **{Match.get("Name", Match.get("name", Name))}**.")

@ActionGroup.include
@Arc.slash_subcommand("import", "Import a custom action from JSON/JSONC (opens modal if omitted).")
async def ImportActionCommand(Context: Arc.GatewayContext, Jsonc: Arc.Option[Typing.Optional[str], Arc.StrParams("Inline JSON/JSONC action definition.", name = "jsonc")] = None, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CharacterID: str = str(ActiveRecord.get("ID", ""))
    if (Jsonc is None) or (not Jsonc.strip()):
        ModalView: ActionImportModal = ActionImportModal(CharacterID, Platform)
        await Context.respond_with_modal(ModalView)
        MiruClient.start_modal(ModalView)
        return

    try:
        ParsedData: dict[str, Typing.Any] = JSONCParser.ParseJSONC(Jsonc)
        Created   : dict[str, Typing.Any] = await Platform.CreateCharacterAction(CharacterID, ParsedData)
        await Context.respond(f"Imported action **{Created.get("Name", ParsedData.get("name", "Action"))}**.")

    except Exception as ImportError:
        await Context.respond(f"Failed to import action: {str(ImportError)}", flags = Hikari.MessageFlag.EPHEMERAL)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
