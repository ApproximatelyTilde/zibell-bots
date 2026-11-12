import json                                    as JSONLibrary
import typing                                  as Typing
import arc                                     as Arc
import hikari                                  as Hikari
import miru                                    as Miru
import Common.Decorators.AuthorizationDecorators as AuthorizationDecorators
import Common.Services.TargetResolverService   as TargetResolver
import Boffn.Services.AliasingService          as Aliasing
import Boffn.Services.DND5EPlatformClient      as DND5EPlatform

COLOR_SCRIPT_EMBED: int = 0x0030A6

Plugin               : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnAliasingCommands")
SnippetGroup         : Arc.SlashGroup    = Plugin.include_slash_group("snippet", "Manage reusable roll snippets.")
ServerSnippetSubGroup: Arc.SlashSubGroup = SnippetGroup.include_subgroup("server", "Manage server-wide snippets.")
UserVarGroup         : Arc.SlashGroup    = Plugin.include_slash_group("uvar", "Manage user variables.")
ServerVarGroup       : Arc.SlashGroup    = Plugin.include_slash_group("svar", "Manage server variables.")
GlobalVarGroup       : Arc.SlashGroup    = Plugin.include_slash_group("gvar", "Manage global variables.")
CharVarGroup         : Arc.SlashGroup    = Plugin.include_slash_group("cvar", "Manage character variables.")
CounterGroup         : Arc.SlashGroup    = Plugin.include_slash_group("counter", "Manage custom character counters.")

@SnippetGroup.include
@Arc.slash_subcommand("set", "Create or update a personal snippet.")
async def SetSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Content: Arc.Option[str, Arc.StrParams("Snippet expansion content.", name = "content")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    CleanName: str = Name.strip().lower()
    await Platform.CreateSnippet({"Scope": "User", "OwnerID": str(Context.author.id), "Name": CleanName, "Content": Content})
    await Context.respond(f"Saved snippet **`{CleanName}`**.")

@SnippetGroup.include
@Arc.slash_subcommand("list", "List your personal snippets.")
async def ListSnippets(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    Snippets: list[dict[str, Typing.Any]] = await Platform.FetchSnippets(Scope = "User", OwnerID = str(Context.author.id))
    if not Snippets:
        await Context.respond("You have no personal snippets.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Lines: list[str]    = [f"• **`{Item.get("Name", "")}`**: `{str(Item.get("Content", ""))[:80]}`" for Item in Snippets[:25]]
    Embed: Hikari.Embed = Hikari.Embed(title = "Your Snippets", description = "\n".join(Lines), color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED))
    await Context.respond(embed = Embed)

@SnippetGroup.include
@Arc.slash_subcommand("delete", "Delete a personal snippet.")
async def DeleteSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    Snippets: list[dict[str, Typing.Any]]           = await Platform.FetchSnippets(Scope = "User", OwnerID = str(Context.author.id))
    Match   : Typing.Optional[dict[str, Typing.Any]] = next((Item for Item in Snippets if (str(Item.get("Name", "")).lower() == Name.strip().lower())), None)
    if (Match is None):
        await Context.respond(f"Snippet `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.DeleteSnippet(str(Match.get("ID", "")))
    await Context.respond(f"Deleted snippet **`{Name.strip()}`**.")

@SnippetGroup.include
@Arc.slash_subcommand("export", "Export a personal snippet as JSON.")
async def ExportSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    Snippets: list[dict[str, Typing.Any]]           = await Platform.FetchSnippets(Scope = "User", OwnerID = str(Context.author.id))
    Match   : Typing.Optional[dict[str, Typing.Any]] = next((Item for Item in Snippets if (str(Item.get("Name", "")).lower() == Name.strip().lower())), None)
    if (Match is None):
        await Context.respond(f"Snippet `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ExportPayload: str = JSONLibrary.dumps({"Name": Match.get("Name"), "Content": Match.get("Content")})
    await Context.respond(f"```json\n{ExportPayload[:1900]}\n```")

@SnippetGroup.include
@Arc.slash_subcommand("import", "Import a personal snippet from JSON.")
async def ImportSnippet(Context: Arc.GatewayContext, Payload: Arc.Option[str, Arc.StrParams("JSON snippet payload.", name = "payload")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    try:
        Parsed: dict[str, Typing.Any] = JSONLibrary.loads(Payload)
        await Platform.CreateSnippet({"Scope": "User", "OwnerID": str(Context.author.id), "Name": str(Parsed["Name"]).strip(), "Content": str(Parsed["Content"])})
        await Context.respond(f"Imported snippet **`{Parsed["Name"]}`**.")

    except Exception as ImportError:
        await Context.respond(f"Invalid snippet JSON: {str(ImportError)}", flags = Hikari.MessageFlag.EPHEMERAL)

@ServerSnippetSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("set", "Create or update a server snippet.")
async def SetServerSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Content: Arc.Option[str, Arc.StrParams("Snippet expansion content.", name = "content")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server snippets require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.CreateSnippet({"Scope": "Server", "OwnerID": str(Context.author.id), "ServerID": str(Context.guild_id), "Name": Name.strip().lower(), "Content": Content})
    await Context.respond(f"Saved server snippet **`{Name.strip()}`**.")

@ServerSnippetSubGroup.include
@Arc.slash_subcommand("list", "List server snippets.")
async def ListServerSnippets(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server snippets require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Snippets: list[dict[str, Typing.Any]] = await Platform.FetchSnippets(Scope = "Server", ServerID = str(Context.guild_id))
    if not Snippets:
        await Context.respond("This server has no snippets.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Lines: list[str]    = [f"• **`{Item.get("Name", "")}`**: `{str(Item.get("Content", ""))[:80]}`" for Item in Snippets[:25]]
    Embed: Hikari.Embed = Hikari.Embed(title = "Server Snippets", description = "\n".join(Lines), color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED))
    await Context.respond(embed = Embed)

@ServerSnippetSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("delete", "Delete a server snippet.")
async def DeleteServerSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server snippets require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Snippets: list[dict[str, Typing.Any]]           = await Platform.FetchSnippets(Scope = "Server", ServerID = str(Context.guild_id))
    Match   : Typing.Optional[dict[str, Typing.Any]] = next((Item for Item in Snippets if (str(Item.get("Name", "")).lower() == Name.strip().lower())), None)
    if (Match is None):
        await Context.respond(f"Server snippet `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.DeleteSnippet(str(Match.get("ID", "")))
    await Context.respond(f"Deleted server snippet **`{Name.strip()}`**.")

@ServerSnippetSubGroup.include
@Arc.slash_subcommand("export", "Export a server snippet as JSON.")
async def ExportServerSnippet(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Snippet name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server snippets require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Snippets: list[dict[str, Typing.Any]]           = await Platform.FetchSnippets(Scope = "Server", ServerID = str(Context.guild_id))
    Match   : Typing.Optional[dict[str, Typing.Any]] = next((Item for Item in Snippets if (str(Item.get("Name", "")).lower() == Name.strip().lower())), None)
    if (Match is None):
        await Context.respond(f"Server snippet `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ExportPayload: str = JSONLibrary.dumps({"Name": Match.get("Name"), "Content": Match.get("Content")})
    await Context.respond(f"```json\n{ExportPayload[:1900]}\n```")

@ServerSnippetSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("import", "Import a server snippet from JSON.")
async def ImportServerSnippet(Context: Arc.GatewayContext, Payload: Arc.Option[str, Arc.StrParams("JSON snippet payload.", name = "payload")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server snippets require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    try:
        Parsed: dict[str, Typing.Any] = JSONLibrary.loads(Payload)
        await Platform.CreateSnippet({"Scope": "Server", "ServerID": str(Context.guild_id), "Name": str(Parsed["Name"]).strip(), "Content": str(Parsed["Content"])})
        await Context.respond(f"Imported server snippet **`{Parsed["Name"]}`**.")

    except Exception as ImportError:
        await Context.respond(f"Invalid snippet JSON: {str(ImportError)}", flags = Hikari.MessageFlag.EPHEMERAL)

@UserVarGroup.include
@Arc.slash_subcommand("set", "Set a user variable.")
async def SetUserVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Value: Arc.Option[str, Arc.StrParams("Variable value.", name = "value")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    await Platform.SaveUserVariable(str(Context.author.id), Name.strip(), Value)
    await Context.respond(f"Set user variable **`{Name.strip()}`**.")

@UserVarGroup.include
@Arc.slash_subcommand("list", "List your user variables.")
async def ListUserVars(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    Payload  : dict[str, Typing.Any] = await Platform.FetchUserVariables(str(Context.author.id))
    Variables: dict[str, Typing.Any] = dict(Payload.get("Variables", {}))
    Lines    : list[str]             = [f"• **`{Key}`**: `{str(Val)[:60]}`" for Key, Val in Variables.items()]
    await Context.respond(embed = Hikari.Embed(title = "User Variables", description = "\n".join(Lines)[:4000] if Lines else "None.", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))

@UserVarGroup.include
@Arc.slash_subcommand("delete", "Delete a user variable.")
async def DeleteUserVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    await Platform.DeleteUserVariable(str(Context.author.id), Name.strip())
    await Context.respond(f"Deleted user variable **`{Name.strip()}`**.")

@ServerVarGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("set", "Set a server variable.")
async def SetServerVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Value: Arc.Option[str, Arc.StrParams("Variable value.", name = "value")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server variables require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.SaveServerVariable(str(Context.guild_id), Name.strip(), Value)
    await Context.respond(f"Set server variable **`{Name.strip()}`**.")

@ServerVarGroup.include
@Arc.slash_subcommand("list", "List server variables.")
async def ListServerVars(Context: Arc.GatewayContext, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server variables require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Payload  : dict[str, Typing.Any] = await Platform.FetchServerVariables(str(Context.guild_id))
    Variables: dict[str, Typing.Any] = dict(Payload.get("Variables", {}))
    Lines    : list[str]             = [f"• **`{Key}`**: `{str(Val)[:60]}`" for Key, Val in Variables.items()]
    await Context.respond(embed = Hikari.Embed(title = "Server Variables", description = "\n".join(Lines)[:4000] if Lines else "None.", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))

@ServerVarGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("delete", "Delete a server variable.")
async def DeleteServerVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server variables require a server context.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.DeleteServerVariable(str(Context.guild_id), Name.strip())
    await Context.respond(f"Deleted server variable **`{Name.strip()}`**.")

@GlobalVarGroup.include
@Arc.slash_subcommand("set", "Create or update a global variable.")
async def SetGlobalVar(Context: Arc.GatewayContext, Content: Arc.Option[str, Arc.StrParams("Global variable content.", name = "content")], Name: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional label.", name = "name")] = None, VarID: Arc.Option[Typing.Optional[str], Arc.StrParams("Existing gvar ID to update.", name = "id")] = None, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (VarID is not None) and VarID.strip():
        CleanID: str = VarID.strip()
        await Platform.UpsertGlobalVariable(GvarID = CleanID, Content = Content, Name = Name, OwnerID = str(Context.author.id))
        SavedID: str = CleanID

    else:
        SavedID = await Platform.CreateGlobalVariable(Content = Content, Name = Name, OwnerID = str(Context.author.id))

    await Context.respond(f"Saved global variable `{SavedID}`.")

@GlobalVarGroup.include
@Arc.slash_subcommand("list", "List your global variables or inspect one by ID.")
async def ListGlobalVar(Context: Arc.GatewayContext, VarID: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional global variable ID.", name = "id")] = None, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    if (VarID is not None) and VarID.strip():
        CleanID: str                   = VarID.strip()
        Record : dict[str, Typing.Any] = await Platform.FetchGlobalVariable(CleanID)
        await Context.respond(embed = Hikari.Embed(title = f"Gvar: {Record.get("Name") or CleanID}", description = f"```\n{str(Record.get("Content", ""))[:1900]}\n```", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))
        return

    Records: list[dict[str, Typing.Any]] = await Platform.ListGlobalVariables(OwnerID = str(Context.author.id))
    Lines  : list[str]                   = [f"• **`{Item.get("Name") or Item.get("ID")}`** (`{Item.get("ID")}`)" for Item in Records[:25]]
    await Context.respond(embed = Hikari.Embed(title = "Global Variables", description = "\n".join(Lines)[:4000] if Lines else "None.", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))

@GlobalVarGroup.include
@Arc.slash_subcommand("delete", "Delete a global variable by ID.")
async def DeleteGlobalVar(Context: Arc.GatewayContext, VarID: Arc.Option[str, Arc.StrParams("Global variable ID.", name = "id")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject()) -> None:
    Deleted: bool = await Platform.DeleteGlobalVariable(VarID.strip())
    if not Deleted:
        await Context.respond(f"Global variable `{VarID.strip()}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Context.respond(f"Deleted global variable `{VarID.strip()}`.")

@CharVarGroup.include
@Arc.slash_subcommand("set", "Set a variable on your active character.")
async def SetCharVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Value: Arc.Option[str, Arc.StrParams("Variable value.", name = "value")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.SetCharacterVariables(str(ActiveRecord.get("ID", "")), {"Name": Name.strip(), "Value": Value})
    await Context.respond(f"Set character variable **`{Name.strip()}`**.")

@CharVarGroup.include
@Arc.slash_subcommand("list", "List variables on your active character.")
async def ListCharVars(Context: Arc.GatewayContext, Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Variables: dict[str, Typing.Any] = ActiveRecord.get("DetailData", {}).get("Variables", {})
    Lines    : list[str]             = [f"• **`{Key}`**: `{str(Val)[:60]}`" for Key, Val in Variables.items()]
    await Context.respond(embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Variables", description = "\n".join(Lines)[:4000] if Lines else "None.", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))

@CharVarGroup.include
@Arc.slash_subcommand("delete", "Delete a variable from your active character.")
async def DeleteCharVar(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Variable name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.SetCharacterVariables(str(ActiveRecord.get("ID", "")), {"Name": Name.strip(), "Value": None})
    await Context.respond(f"Deleted character variable **`{Name.strip()}`**.")

@CounterGroup.include
@Arc.slash_subcommand("create", "Create a custom counter on your active character.")
async def CreateCounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Counter name.", name = "name")], Maximum: Arc.Option[int, Arc.IntParams("Maximum value.", name = "max")] = 1, Minimum: Arc.Option[int, Arc.IntParams("Minimum value.", name = "min")] = 0, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.CreateOrUpdateCounter(str(ActiveRecord.get("ID", "")), {"Name": Name.strip(), "MinValue": Minimum, "MaxValue": Maximum, "Value": Maximum})
    await Context.respond(f"Created counter **`{Name.strip()}`** ({Minimum}–{Maximum}).")

@CounterGroup.include
@Arc.slash_subcommand("display", "Display a custom counter value.")
async def DisplayCounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Counter name.", name = "name")], Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Counters: dict[str, dict[str, Typing.Any]] = dict(ActiveRecord.get("DetailData", {}).get("CustomCounters", {}))
    Target  : Typing.Optional[str]             = next((Key for Key in Counters if (Key.lower() == Name.strip().lower())), None)
    if (Target is None):
        await Context.respond(f"Counter `{Name}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Entry: dict[str, Typing.Any] = Counters[Target]
    await Context.respond(f"**{Target}**: `{Entry.get("Value", 0)}/{Entry.get("MaxValue", Entry.get("Max", 0))}`")

@CounterGroup.include
@Arc.slash_subcommand("list", "List all custom counters on your active character.")
async def ListCounters(Context: Arc.GatewayContext, Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Counters: dict[str, dict[str, Typing.Any]] = dict(ActiveRecord.get("DetailData", {}).get("CustomCounters", {}))
    Lines   : list[str]                        = [f"• **{CounterName}**: `{Entry.get("Value", 0)}/{Entry.get("MaxValue", Entry.get("Max", 0))}`" for CounterName, Entry in Counters.items()]
    await Context.respond(embed = Hikari.Embed(title = f"{ActiveRecord.get("Name", "Hero")} — Counters", description = "\n".join(Lines)[:4000] if Lines else "None.", color = Hikari.Color.from_int(COLOR_SCRIPT_EMBED)))

@CounterGroup.include
@Arc.slash_subcommand("edit", "Modify a custom counter by delta or explicit value.")
async def EditCounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Counter name.", name = "name")], Delta: Arc.Option[Typing.Optional[int], Arc.IntParams("Delta to add/subtract.", name = "delta")] = None, Value: Arc.Option[Typing.Optional[int], Arc.IntParams("Explicit value to set.", name = "value")] = None, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Result : dict[str, Typing.Any] = await Platform.MutateCounter(str(ActiveRecord.get("ID", "")), Name.strip(), Delta = Delta, Value = Value)
    Counter: dict[str, Typing.Any] = Result.get("Counter", Result)
    await Context.respond(f"Updated counter **`{Name.strip()}`**: `{Counter.get("Value", Value)}`")

@CounterGroup.include
@Arc.slash_subcommand("reset", "Reset a custom counter to its maximum value.")
async def ResetCounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Counter name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Platform.MutateCounter(str(ActiveRecord.get("ID", "")), Name.strip(), Operation = "reset")
    await Context.respond(f"Reset counter **`{Name.strip()}`**.")

@CounterGroup.include
@Arc.slash_subcommand("delete", "Delete a custom counter.")
async def DeleteCounter(Context: Arc.GatewayContext, Name: Arc.Option[str, Arc.StrParams("Counter name.", name = "name")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), Resolver: TargetResolver.TargetResolverService = Arc.inject()) -> None:
    IsValid, ActiveRecord, GuardMessage = await Resolver.ValidateActiveCharacter(Context.author.id, Context.channel_id)
    if (not IsValid) or (ActiveRecord is None):
        await Context.respond(GuardMessage or "Select a character first.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    Deleted: bool = await Platform.DeleteCounter(str(ActiveRecord.get("ID", "")), Name.strip())
    if not Deleted:
        await Context.respond(f"Counter `{Name.strip()}` not found.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    await Context.respond(f"Deleted counter **`{Name.strip()}`**.")

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
