import typing as Typing
import hikari as Hikari
import miru   as Miru

COLOR_VERSION_PICKER_EMBED: int            = 0x0030A6
SINGULAR_CATEGORY_MAPPING : dict[str, str] = {
    "Subclasses": "Subclass",
    "Classes"   : "Class",
    "Species"   : "Species",
    "Bestiary"  : "Bestiary",
    "Spacecraft": "Spacecraft",
    "Psionics"  : "Psionic",
    "Careers"   : "Career",
    "Skills"    : "Skill",
    "Vehicles"  : "Vehicle",
    "Robots"    : "Robot",
    "Tables"    : "Table",
    "Worlds"    : "World",
    "Rules"     : "Rule",
    "Items"     : "Item",
    "Features"  : "Feature",
    "Options"   : "Option",
    "Spells"    : "Spell",
    "Monsters"  : "Monster"
}

class VersionSelectButton(Miru.Button):
    def __init__(self, ParentView: "VersionView", VersionItem: dict[str, Typing.Any], Label: str, Style: Hikari.ButtonStyle, SourceCode: str, Disabled: bool) -> None:
        super().__init__(label = Label, style = Style, custom_id = f"compendium_version_{SourceCode}", disabled = Disabled)
        self.ParentView : VersionView                 = ParentView
        self.VersionItem: dict[str, Typing.Any]       = VersionItem
        self.SourceCode : str                         = SourceCode

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleVersionSelection(Context, self.VersionItem, self.SourceCode)

class VersionSelectMenu(Miru.TextSelect):
    def __init__(self, ParentView: "VersionView", Options: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Select Edition / Sourcebook...", options = Options, custom_id = "compendium_select_version")
        self.ParentView: VersionView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        if not self.values:
            return

        SelectedSource: str                                    = self.values[0]
        TargetItem    : Typing.Optional[dict[str, Typing.Any]] = next((Entry for Entry in self.ParentView.VersionsList if (str(Entry.get("Source", "")) == SelectedSource)), None)
        if (TargetItem is not None):
            await self.ParentView.HandleVersionSelection(Context, TargetItem, SelectedSource)

class VersionView(Miru.View):
    def __init__(self, RecordData: dict[str, Typing.Any], FormatterFunction: Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed], AuthorID: Typing.Optional[int] = None, FooterLabel: str = "zibell-bots │ Library") -> None:
        super().__init__(timeout = 300.0)
        self.RecordData       : dict[str, Typing.Any]                                = RecordData
        self.VersionsList     : list[dict[str, Typing.Any]]                          = list(RecordData.get("Versions", []))
        self.FormatterFunction: Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed] = FormatterFunction
        self.AuthorID         : Typing.Optional[int]                                 = AuthorID
        self.FooterLabel      : str                                                  = FooterLabel
        self.CurrentSource    : str                                                  = str(RecordData.get("source") or RecordData.get("Source") or "")
        self.BuildComponents()

    def BuildComponents(self) -> None:
        self.clear_items()
        if (len(self.VersionsList) <= 4):
            for VersionItem in self.VersionsList:
                SourceCode : str                = str(VersionItem.get("Source", ""))
                Year       : int                = int(VersionItem.get("PublicationYear", 0))
                ButtonLabel: str                = f"{SourceCode} ({Year})" if (Year > 0) else SourceCode
                IsCurrent  : bool               = (SourceCode == self.CurrentSource)
                ButtonStyle: Hikari.ButtonStyle = Hikari.ButtonStyle.PRIMARY if IsCurrent else Hikari.ButtonStyle.SECONDARY
                self.add_item(VersionSelectButton(self, VersionItem, ButtonLabel, ButtonStyle, SourceCode, IsCurrent))

        else:
            SelectOptions: list[Miru.SelectOption] = []
            for VersionItem in self.VersionsList[:25]:
                SourceCode : str  = str(VersionItem.get("Source", ""))
                DisplayName: str  = str(VersionItem.get("SourceDisplayName", SourceCode))
                Year       : int  = int(VersionItem.get("PublicationYear", 0))
                IsCurrent  : bool = (SourceCode == self.CurrentSource)
                SelectOptions.append(Miru.SelectOption(label = (f"{SourceCode} ({Year})" if (Year > 0) else SourceCode)[:100], description = DisplayName[:100], value = SourceCode, is_default = IsCurrent))

            if SelectOptions:
                self.add_item(VersionSelectMenu(self, SelectOptions))

    async def HandleVersionSelection(self, Context: Miru.ViewContext, TargetVersionItem: dict[str, Typing.Any], SourceCode: str) -> None:
        if (self.AuthorID is not None) and (int(Context.user.id) != self.AuthorID):
            await Context.respond("Only the command author can switch versions.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        self.CurrentSource = SourceCode
        TargetData: dict[str, Typing.Any] = TargetVersionItem.get("Data", {})
        NewEmbed  : Hikari.Embed          = self.FormatterFunction(TargetData)
        self.BuildComponents()
        await Context.edit_response(embed = NewEmbed, components = self)

def CreateVersionPromptEmbed(CanonicalName: str, CategoryName: str, VersionsList: list[dict[str, Typing.Any]], AccentColor: int = COLOR_VERSION_PICKER_EMBED, FooterLabel: str = "zibell-bots │ Version Selector") -> Hikari.Embed:
    PromptEmbed : Hikari.Embed = Hikari.Embed(title = f"{CanonicalName} — Select Version", description = f"Multiple versions of **{CanonicalName}** were found.\nPlease select which version you would like to view:", color = Hikari.Color.from_int(AccentColor))
    VersionLines: list[str]    = []
    for Index, VersionItem in enumerate(VersionsList, 1):
        SourceCode : str = str(VersionItem.get("Source", ""))
        DisplayName: str = str(VersionItem.get("SourceDisplayName", SourceCode))
        Year       : int = int(VersionItem.get("PublicationYear", 0))
        YearTag    : str = f" ({Year})" if (Year > 0) else ""
        PrimaryTag : str = " **[Primary]**" if VersionItem.get("IsPrimary") else ""
        VersionLines.append(f"{Index}. **{SourceCode}**{YearTag} — *{DisplayName}*{PrimaryTag}")

    PromptEmbed.add_field(name = f"Available Versions ({CategoryName})", value = "\n".join(VersionLines)[:1024], inline = False)
    PromptEmbed.set_footer(text = FooterLabel)
    return PromptEmbed

class UnifiedPickerSelect(Miru.TextSelect):
    def __init__(self, ParentView: "CompendiumUnifiedPickerView", Options: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Choose an entry to view details...", options = Options, custom_id = "compendium_unified_select")
        self.ParentView: CompendiumUnifiedPickerView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleSelection(Context, self.values[0] if self.values else None)

class CompendiumUnifiedPickerView(Miru.View):
    def __init__(self, SearchResults: dict[str, list[dict[str, Typing.Any]]], FormatterMapping: dict[str, Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]], FetchFunction: Typing.Callable[[str, str, Typing.Optional[str]], Typing.Awaitable[Typing.Optional[dict[str, Typing.Any]]]], AuthorID: Typing.Optional[int] = None, MiruClient: Typing.Optional[Miru.Client] = None, FooterLabel: str = "zibell-bots │ Library") -> None:
        super().__init__(timeout = 300.0)
        self.SearchResults   : dict[str, list[dict[str, Typing.Any]]]                                                               = SearchResults
        self.FormatterMapping: dict[str, Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]]                                    = FormatterMapping
        self.FetchFunction   : Typing.Callable[[str, str, Typing.Optional[str]], Typing.Awaitable[Typing.Optional[dict[str, Typing.Any]]]] = FetchFunction
        self.SelectionRecords: dict[str, tuple[str, str, str]]                                                                      = dict()
        self.AuthorID        : Typing.Optional[int]                                                                                 = AuthorID
        self.MiruClient      : Typing.Optional[Miru.Client]                                                                         = MiruClient
        self.FooterLabel     : str                                                                                                  = FooterLabel
        self.BuildSelectMenu()

    def BuildSelectMenu(self) -> None:
        SelectOptions: list[Miru.SelectOption] = []
        for CategoryName, EntriesList in self.SearchResults.items():
            for Entry in EntriesList:
                if (len(SelectOptions) >= 25):
                    break

                CanonicalName       : str       = str(Entry.get("name", Entry.get("Name", "")))
                PrimarySource       : str       = str(Entry.get("source", Entry.get("Source", "")))
                AvailableSourcesList: list[str] = list(Entry.get("AvailableSources", []))
                SourcesString       : str       = f"Sources: {", ".join(AvailableSourcesList)}" if AvailableSourcesList else f"Source: {PrimarySource}"
                CategoryShort       : str       = SINGULAR_CATEGORY_MAPPING.get(CategoryName, CategoryName[:-1] if CategoryName.endswith("s") else CategoryName)
                SelectionValue      : str       = str(len(SelectOptions))
                SelectOptions.append(Miru.SelectOption(label = f"[{CategoryShort}] {CanonicalName}"[:100], description = SourcesString[:100], value = SelectionValue))
                self.SelectionRecords[SelectionValue] = (CategoryName, CanonicalName, PrimarySource)

            if (len(SelectOptions) >= 25):
                break

        if SelectOptions:
            self.add_item(UnifiedPickerSelect(self, SelectOptions))

    async def HandleSelection(self, Context: Miru.ViewContext, SelectedValue: Typing.Optional[str]) -> None:
        if (self.AuthorID is not None) and (int(Context.user.id) != self.AuthorID):
            await Context.respond("Only the command author can select an item.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if (SelectedValue is None):
            return

        SelectedRecord: Typing.Optional[tuple[str, str, str]] = self.SelectionRecords.get(SelectedValue)
        if (SelectedRecord is None):
            await Context.respond("That Library result is no longer available. Run the lookup again.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        CategoryName, CanonicalName, TargetSource = SelectedRecord
        try:
            RecordData: Typing.Optional[dict[str, Typing.Any]] = await self.FetchFunction(CategoryName, CanonicalName, TargetSource if TargetSource else None)

        except Exception:
            await Context.respond(f"Could not load details for **{CanonicalName}** because the Platform request failed.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if (RecordData is None):
            await Context.respond(f"Could not load details for **{CanonicalName}**.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        FormatterFunction: Typing.Optional[Typing.Callable[[dict[str, Typing.Any]], Hikari.Embed]] = self.FormatterMapping.get(CategoryName)
        if (FormatterFunction is None):
            await Context.respond(f"No renderer available for {CategoryName}.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        ResultEmbed : Hikari.Embed                = FormatterFunction(RecordData)
        VersionsList: list[dict[str, Typing.Any]] = list(RecordData.get("Versions", []))
        if (len(VersionsList) > 1):
            ActiveVersionView: VersionView = VersionView(RecordData = RecordData, FormatterFunction = FormatterFunction, AuthorID = self.AuthorID, FooterLabel = self.FooterLabel)
            self.stop()
            await Context.edit_response(embed = ResultEmbed, components = ActiveVersionView)
            if (self.MiruClient is not None):
                self.MiruClient.start_view(ActiveVersionView, bind_to = Context.message)

        else:
            self.stop()
            await Context.edit_response(embed = ResultEmbed, components = [])
