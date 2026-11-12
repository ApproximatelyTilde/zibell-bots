import typing                                    as Typing
import arc                                       as Arc
import hikari                                    as Hikari
import miru                                      as Miru
import Common.Application.Components.VersionView as VersionView
import Common.Services.DebugService              as Debug
import Common.Services.ServerSettingsService     as ServerSettings
import Boffn.Services.CompendiumTagRenderer      as TagRenderer
import Boffn.Services.DND5EPlatformClient        as DND5EPlatform

COLOR_LOOKUP_EMBED: int = 0x0030A6
COLOR_ERROR_EMBED : int = 0xA60000

Plugin     : Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnLookupCommands")
LookupGroup: Arc.SlashGroup    = Plugin.include_slash_group("lookup", "Search the Dungeons & Dragons compendium.")

RENDERER: TagRenderer.CompendiumTagRenderer = TagRenderer.CompendiumTagRenderer()

def FormatWithDefaultMode(Formatter: Typing.Callable[[dict[str, Typing.Any], str], Hikari.Embed]) -> Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]:
    def Wrapped(Data: dict[str, Typing.Any]) -> Hikari.Embed:
        return Formatter(Data, ServerSettings.DEFAULT_RULESET_ENFORCEMENT_MODE)

    return Wrapped

async def ExecuteEntityLookup(Context: Arc.GatewayContext, Query: str, CategoryName: str, Source: Typing.Optional[str], FetchFunction: Typing.Callable[[str, Typing.Optional[str]], Typing.Awaitable[Typing.Optional[dict[str, Typing.Any]]]], FormatterFunction: Typing.Callable[[dict[str, Typing.Any], str], Hikari.Embed], Platform: DND5EPlatform.DND5EPlatformClient, MiruClient: Miru.Client) -> None:
    QueryName: str = Query.strip()
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"{CategoryName} Lookup Initiated: Query=\"{QueryName}\", Source=\"{Source}\"")
    Record: Typing.Optional[dict[str, Typing.Any]] = await FetchFunction(QueryName, Source)
    if (Record is not None):
        VersionsList  : list[dict[str, Typing.Any]]                            = list(Record.get("Versions", []))
        WrappedFormat : Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed] = FormatWithDefaultMode(FormatterFunction)
        if (Source is not None) or (len(VersionsList) <= 1):
            ResultEmbed: Hikari.Embed = WrappedFormat(Record)
            if (len(VersionsList) > 1):
                ActiveVersionView: VersionView.VersionView = VersionView.VersionView(RecordData = Record, FormatterFunction = WrappedFormat, AuthorID = int(Context.author.id), FooterLabel = "Boffn │ Compendium")
                ResponseProxy    : Typing.Any              = await Context.respond(embed = ResultEmbed, components = ActiveVersionView)
                BoundMessage     : Typing.Any              = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
                MiruClient.start_view(ActiveVersionView, bind_to = BoundMessage)
                return

            await Context.respond(embed = ResultEmbed)
            return

        PromptEmbed      : Hikari.Embed            = VersionView.CreateVersionPromptEmbed(str(Record.get("name", QueryName)), CategoryName, VersionsList, AccentColor = COLOR_LOOKUP_EMBED, FooterLabel = "Boffn │ Compendium Version Selector")
        ActiveVersionView                          = VersionView.VersionView(RecordData = Record, FormatterFunction = WrappedFormat, AuthorID = int(Context.author.id), FooterLabel = "Boffn │ Compendium")
        ResponseProxy                              = await Context.respond(embed = PromptEmbed, components = ActiveVersionView)
        BoundMessage                               = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
        MiruClient.start_view(ActiveVersionView, bind_to = BoundMessage)
        return

    SearchResponse  : dict[str, Typing.Any]       = await Platform.SearchCompendium(QueryName, Category = CategoryName, Limit = 5)
    CategoryResults : list[dict[str, Typing.Any]] = SearchResponse.get("Results", {}).get(CategoryName, [])
    CloseMatches    : list[str]                   = [str(Entry.get("name", "")) for Entry in CategoryResults if Entry.get("name")]
    SuggestionText  : str                         = (f"\n\nDid you mean: {", ".join(f"`{MatchItem}`" for MatchItem in CloseMatches)}?") if CloseMatches else ""
    CategorySingular: str                         = VersionView.SINGULAR_CATEGORY_MAPPING.get(CategoryName, CategoryName[:-1] if CategoryName.endswith("s") else CategoryName)
    NotFoundEmbed   : Hikari.Embed                = Hikari.Embed(title = f"{CategorySingular} Not Found", description = f"No {CategoryName.lower()} found matching `{QueryName}` in the compendium.{SuggestionText}", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
    NotFoundEmbed.set_footer(text = "Boffn │ Compendium Lookup")
    await Context.respond(embed = NotFoundEmbed)

@LookupGroup.include
@Arc.slash_subcommand("all", "Search across all compendium categories.")
async def LookupAllCommand(Context: Arc.GatewayContext, Query: Arc.Option[str, Arc.StrParams("Search query.", name = "query")], Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
    SearchResponse: dict[str, Typing.Any]                  = await Platform.SearchCompendium(Query.strip(), Limit = 5)
    ResultsMap    : dict[str, list[dict[str, Typing.Any]]] = SearchResponse.get("Results", {})
    ActiveResults : dict[str, list[dict[str, Typing.Any]]] = {Category: Entries for Category, Entries in ResultsMap.items() if Entries}
    if not ActiveResults:
        EmptyEmbed: Hikari.Embed = Hikari.Embed(title = "No Results Found", description = f"No compendium entries matched `{Query.strip()}`.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        EmptyEmbed.set_footer(text = "Boffn │ Compendium Lookup")
        await Context.respond(embed = EmptyEmbed)
        return

    OverviewEmbed: Hikari.Embed = Hikari.Embed(title = f"Compendium Search: \"{Query.strip()}\"", description = "Select an entry below from the dropdown menu to inspect its details:", color = Hikari.Color.from_int(COLOR_LOOKUP_EMBED))
    for CategoryName, EntriesList in ActiveResults.items():
        Lines: list[str] = [f"• **{Entry.get("name", "")}** *({Entry.get("source", "")})*" for Entry in EntriesList[:4]]
        if Lines and (len(OverviewEmbed.fields) < 25):
            OverviewEmbed.add_field(name = CategoryName, value = "\n".join(Lines)[:1020], inline = True)

    OverviewEmbed.set_footer(text = "Boffn │ Compendium Lookup")
    RawFormatters: dict[str, Typing.Callable[[dict[str, Typing.Any], str], Hikari.Embed]] = {
        "Spells"     : RENDERER.FormatSpellEmbed,
        "Monsters"   : RENDERER.FormatMonsterEmbed,
        "Items"      : RENDERER.FormatItemEmbed,
        "Features"   : RENDERER.FormatFeatureEmbed,
        "Options"    : RENDERER.FormatOptionEmbed,
        "Rules"      : RENDERER.FormatRuleEmbed,
        "Classes"    : RENDERER.FormatClassEmbed,
        "Subclasses" : RENDERER.FormatSubclassEmbed,
        "Backgrounds": RENDERER.FormatBackgroundEmbed,
        "Species"    : RENDERER.FormatSpeciesEmbed,
        "Conditions" : RENDERER.FormatConditionEmbed,
        "Deities"    : RENDERER.FormatDeityEmbed,
        "Vehicles"   : RENDERER.FormatVehicleEmbed
    }
    FormatterMapping: dict[str, Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]] = {Category: FormatWithDefaultMode(Formatter) for Category, Formatter in RawFormatters.items()}
    PickerView      : VersionView.CompendiumUnifiedPickerView                           = VersionView.CompendiumUnifiedPickerView(SearchResults = ActiveResults, FormatterMapping = FormatterMapping, FetchFunction = Platform.FetchEntityRulesData, AuthorID = int(Context.author.id), MiruClient = MiruClient, FooterLabel = "Boffn │ Compendium")
    ResponseProxy   : Typing.Any                                                        = await Context.respond(embed = OverviewEmbed, components = PickerView)
    BoundMessage    : Typing.Any                                                        = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
    MiruClient.start_view(PickerView, bind_to = BoundMessage)

def RegisterLookupSubcommand(SubcommandName: str, CategoryName: str, Description: str, FetchAttr: str, Formatter: Typing.Callable[[dict[str, Typing.Any], str], Hikari.Embed]) -> None:
    @LookupGroup.include
    @Arc.slash_subcommand(SubcommandName, Description)
    async def CategoryCommand(Context: Arc.GatewayContext, Query: Arc.Option[str, Arc.StrParams("Entry name to look up.", name = "query")], Source: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional sourcebook code.", name = "source")] = None, Platform: DND5EPlatform.DND5EPlatformClient = Arc.inject(), MiruClient: Miru.Client = Arc.inject()) -> None:
        FetchFn = getattr(Platform, FetchAttr)
        await ExecuteEntityLookup(Context, Query, CategoryName, Source, FetchFn, Formatter, Platform, MiruClient)

RegisterLookupSubcommand("spell", "Spells", "Look up a spell.", "FetchSpellDetails", RENDERER.FormatSpellEmbed)
RegisterLookupSubcommand("monster", "Monsters", "Look up a monster.", "FetchMonsterDetails", RENDERER.FormatMonsterEmbed)
RegisterLookupSubcommand("item", "Items", "Look up an item.", "FetchItemDetails", RENDERER.FormatItemEmbed)
RegisterLookupSubcommand("feature", "Features", "Look up a feat or feature.", "FetchFeatDetails", RENDERER.FormatFeatureEmbed)
RegisterLookupSubcommand("option", "Options", "Look up an optional class feature.", "FetchOptionDetails", RENDERER.FormatOptionEmbed)
RegisterLookupSubcommand("rule", "Rules", "Look up a rule or mechanic.", "FetchRuleDetails", RENDERER.FormatRuleEmbed)
RegisterLookupSubcommand("class", "Classes", "Look up a character class.", "FetchClassDetails", RENDERER.FormatClassEmbed)
RegisterLookupSubcommand("subclass", "Subclasses", "Look up a subclass.", "FetchSubclassDetails", RENDERER.FormatSubclassEmbed)
RegisterLookupSubcommand("background", "Backgrounds", "Look up a background.", "FetchBackgroundDetails", RENDERER.FormatBackgroundEmbed)
RegisterLookupSubcommand("species", "Species", "Look up a species.", "FetchSpeciesDetails", RENDERER.FormatSpeciesEmbed)
RegisterLookupSubcommand("condition", "Conditions", "Look up a condition.", "FetchConditionDetails", RENDERER.FormatConditionEmbed)
RegisterLookupSubcommand("deity", "Deities", "Look up a deity.", "FetchDeityDetails", RENDERER.FormatDeityEmbed)
RegisterLookupSubcommand("vehicle", "Vehicles", "Look up a vehicle.", "FetchVehicleDetails", RENDERER.FormatVehicleEmbed)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
