import typing                                   as Typing
import arc                                      as Arc
import hikari                                   as Hikari
import miru                                     as Miru
import Common.Application.Components.VersionView as VersionView
import Common.Services.DebugService             as Debug
import Beepr.Services.MGT2ECompendiumRenderer   as MGT2ERenderer
import Beepr.Services.MGT2EPlatformClient       as MGT2EPlatform

COLOR_LOOKUP_EMBED: int = 0x005E5E
COLOR_ERROR_EMBED : int = 0xA60000

Plugin     : Arc.GatewayPlugin = Arc.GatewayPlugin("BeeprLookupCommands")
LookupGroup: Arc.SlashGroup    = Plugin.include_slash_group("lookup", "Search the Mongoose Traveller Library.")

RENDERER: MGT2ERenderer.MGT2ECompendiumRenderer = MGT2ERenderer.MGT2ECompendiumRenderer()

async def ExecuteEntityLookup(Context: Arc.GatewayContext, Query: str, CategoryName: str, Source: Typing.Optional[str], Platform: MGT2EPlatform.MGT2EPlatformClient, MiruClient: Miru.Client) -> None:
    QueryName: str = Query.strip()
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"MGT2E {CategoryName} Lookup Initiated: Query=\"{QueryName}\", Source=\"{Source}\"")
    try:
        Record: Typing.Optional[dict[str, Typing.Any]] = await Platform.FetchMGT2EEntityLookup(CategoryName, QueryName, Source = Source)

    except Exception as LookupException:
        Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"MGT2E Library Lookup Failed: Category=\"{CategoryName}\", Query=\"{QueryName}\", ErrorType=\"{type(LookupException).__name__}\"")
        ErrorEmbed: Hikari.Embed = Hikari.Embed(title = "Library Lookup Failed", description = "The Platform could not complete this Library lookup. Please try again shortly.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        ErrorEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
        return

    if (Record is not None):
        VersionsList: list[dict[str, Typing.Any]] = list(Record.get("Versions", []))
        ResultEmbed : Hikari.Embed                = RENDERER.FormatEntityEmbed(Record)
        if (Source is None) and (len(VersionsList) > 1):
            PromptEmbed      : Hikari.Embed            = VersionView.CreateVersionPromptEmbed(str(Record.get("name") or Record.get("Name") or QueryName), CategoryName, VersionsList, AccentColor = COLOR_LOOKUP_EMBED, FooterLabel = "Beepr │ Mongoose Traveller Library")
            ActiveVersionView: VersionView.VersionView = VersionView.VersionView(RecordData = Record, FormatterFunction = RENDERER.FormatEntityEmbed, AuthorID = int(Context.author.id), FooterLabel = "Beepr │ Mongoose Traveller Library")
            ResponseProxy    : Typing.Any              = await Context.respond(embed = PromptEmbed, components = ActiveVersionView)
            BoundMessage     : Typing.Any              = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
            MiruClient.start_view(ActiveVersionView, bind_to = BoundMessage)
            return

        if (len(VersionsList) > 1):
            ActiveVersionView = VersionView.VersionView(RecordData = Record, FormatterFunction = RENDERER.FormatEntityEmbed, AuthorID = int(Context.author.id), FooterLabel = "Beepr │ Mongoose Traveller Library")
            ResponseProxy     = await Context.respond(embed = ResultEmbed, components = ActiveVersionView)
            BoundMessage      = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
            MiruClient.start_view(ActiveVersionView, bind_to = BoundMessage)
            return

        await Context.respond(embed = ResultEmbed)
        return

    try:
        SearchResponse: dict[str, Typing.Any] = await Platform.SearchMGT2ELookup(QueryName, Category = CategoryName, Limit = 5)

    except Exception as SearchException:
        Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"MGT2E Library Suggestions Failed: Category=\"{CategoryName}\", Query=\"{QueryName}\", ErrorType=\"{type(SearchException).__name__}\"")
        ErrorEmbed = Hikari.Embed(title = "Library Lookup Failed", description = "The Platform could not complete this Library lookup. Please try again shortly.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        ErrorEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CategoryResults : list[dict[str, Typing.Any]] = SearchResponse.get("Results", {}).get(CategoryName, [])
    CloseMatches    : list[str]                   = [str(Entry.get("Name", "")) for Entry in CategoryResults if Entry.get("Name")]
    JoinedMatches   : str                         = ", ".join([f"`{MatchItem}`" for MatchItem in CloseMatches])
    SuggestionText  : str                         = f"\n\nDid you mean: {JoinedMatches}?" if CloseMatches else ""
    CategorySingular: str                         = VersionView.SINGULAR_CATEGORY_MAPPING.get(CategoryName, CategoryName[:-1] if CategoryName.endswith("s") else CategoryName)
    NotFoundEmbed   : Hikari.Embed                = Hikari.Embed(title = f"{CategorySingular} Not Found", description = f"No {CategoryName.lower()} found matching `{QueryName}` in the Mongoose Traveller Library.{SuggestionText}", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
    NotFoundEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
    await Context.respond(embed = NotFoundEmbed)

async def ExecuteUnifiedLookup(Context: Arc.GatewayContext, SearchQuery: str, Platform: MGT2EPlatform.MGT2EPlatformClient, MiruClient: Miru.Client) -> None:
    QueryText: str = SearchQuery.strip()
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"MGT2E Unified Library Lookup Initiated: Query=\"{QueryText}\"")
    try:
        SearchResponse: dict[str, Typing.Any] = await Platform.SearchMGT2ELookup(QueryText, Limit = 5)

    except Exception as SearchException:
        Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"MGT2E Unified Library Lookup Failed: Query=\"{QueryText}\", ErrorType=\"{type(SearchException).__name__}\"")
        ErrorEmbed: Hikari.Embed = Hikari.Embed(title = "Library Search Failed", description = "The Platform could not complete this Library search. Please try again shortly.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        ErrorEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ResultsMap       : dict[str, list[dict[str, Typing.Any]]] = SearchResponse.get("Results", {})
    ActiveResults    : dict[str, list[dict[str, Typing.Any]]] = {Category: Entries for Category, Entries in ResultsMap.items() if Entries}
    TotalMatchesCount: int                                    = sum(len(Entries) for Entries in ActiveResults.values())
    if (TotalMatchesCount == 0):
        EmptyEmbed: Hikari.Embed = Hikari.Embed(title = "No Results Found", description = f"No Mongoose Traveller Library entries matched `{QueryText}` across any category.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        EmptyEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
        await Context.respond(embed = EmptyEmbed)
        return

    OverviewEmbed: Hikari.Embed = Hikari.Embed(title = f"Mongoose Traveller Library: \"{QueryText}\"", description = "Select an entry below to inspect its details:", color = Hikari.Color.from_int(COLOR_LOOKUP_EMBED))
    for CategoryName, EntriesList in ActiveResults.items():
        if ((len(OverviewEmbed.fields) >= 25) or (OverviewEmbed.total_length() >= 5200)):
            break

        LinesList: list[str] = []
        for Entry in EntriesList[:4]:
            NameText     : str        = str(Entry.get("Name", ""))
            SourceText   : str        = str(Entry.get("Source", ""))
            AvailableList: list[str]  = [str(Item) for Item in Entry.get("AvailableSources", [])]
            AvailableText: str        = ", ".join(AvailableList)
            SourceTag    : str        = f" *({AvailableText})*" if (len(AvailableList) > 1) else f" *({SourceText})*"
            PageValue    : Typing.Any = Entry.get("Page")
            PageTag      : str        = f" p. {PageValue}" if (PageValue is not None) else ""
            LinesList.append(f"• **{NameText[:150]}**{SourceTag[:80]}{PageTag[:30]}")

        if LinesList:
            FieldText : str = "\n".join(LinesList)
            FieldLimit: int = min(1024, 5800 - OverviewEmbed.total_length() - len(CategoryName))
            if (FieldLimit > 0):
                OverviewEmbed.add_field(name = CategoryName, value = FieldText[:FieldLimit], inline = True)

    OverviewEmbed.set_footer(text = "Beepr │ Mongoose Traveller Library")
    FormatterMapping: dict[str, Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]] = {CategoryName: RENDERER.FormatEntityEmbed for CategoryName in ActiveResults}
    PickerView      : VersionView.CompendiumUnifiedPickerView                           = VersionView.CompendiumUnifiedPickerView(SearchResults = ActiveResults, FormatterMapping = FormatterMapping, FetchFunction = Platform.FetchMGT2EEntityLookup, AuthorID = int(Context.author.id), MiruClient = MiruClient, FooterLabel = "Beepr │ Mongoose Traveller Library")
    ResponseProxy   : Typing.Any                                                        = await Context.respond(embed = OverviewEmbed, components = PickerView)
    BoundMessage    : Typing.Any                                                        = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
    MiruClient.start_view(PickerView, bind_to = BoundMessage)

def RegisterCategorySubcommand(SubcommandName: str, CategoryName: str, Description: str) -> None:
    @LookupGroup.include
    @Arc.slash_subcommand(SubcommandName, Description)
    async def CategoryCommand(Context: Arc.GatewayContext, Query: Arc.Option[str, Arc.StrParams("Entry name to look up.", name = "query")], Source: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional sourcebook code.", name = "source")] = None, Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
        await ExecuteEntityLookup(Context, Query, CategoryName, Source, Platform, MiruClient)

@LookupGroup.include
@Arc.slash_subcommand("all", "Search across all Mongoose Traveller Library categories.")
async def LookupAllCommand(Context: Arc.GatewayContext, Query: Arc.Option[str, Arc.StrParams("Search query.", name = "query")], Platform: MGT2EPlatform.MGT2EPlatformClient = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    await ExecuteUnifiedLookup(Context, Query, Platform, MiruClient)

RegisterCategorySubcommand("item", "Items", "Look up gear, weapons, armor, or equipment.")
RegisterCategorySubcommand("career", "Careers", "Look up a Mongoose Traveller career.")
RegisterCategorySubcommand("skill", "Skills", "Look up a Mongoose Traveller skill.")
RegisterCategorySubcommand("spacecraft", "Spacecraft", "Look up a spacecraft or starship.")
RegisterCategorySubcommand("vehicle", "Vehicles", "Look up a vehicle.")
RegisterCategorySubcommand("robot", "Robots", "Look up a robot or drone.")
RegisterCategorySubcommand("species", "Species", "Look up a species.")
RegisterCategorySubcommand("psionic", "Psionics", "Look up a psionic talent or power.")
RegisterCategorySubcommand("bestiary", "Bestiary", "Look up a creature or animal.")
RegisterCategorySubcommand("table", "Tables", "Look up a reference table.")
RegisterCategorySubcommand("world", "Worlds", "Look up a world or UWP entry.")
RegisterCategorySubcommand("rule", "Rules", "Look up a rule or mechanic.")

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
