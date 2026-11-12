import typing as Typing
import hikari as Hikari

COLOR_MGT2E_LOOKUP_EMBED: int      = 0x005E5E
MAX_EMBED_TITLE_LENGTH  : int      = 256
MAX_EMBED_FIELD_NAME    : int      = 256
MAX_EMBED_FIELD_VALUE   : int      = 1024
MAX_EMBED_FIELD_COUNT   : int      = 25
MAX_EMBED_TOTAL_LENGTH  : int      = 5900
FOOTER_TEXT             : str      = "Beepr │ Mongoose Traveller Library"
EXCLUDED_FIELD_KEYS     : set[str] = {
    "name",
    "source",
    "page",
    "entries",
    "description",
    "category",
    "versions"
}

class MGT2ECompendiumRenderer:
    def TruncateText(self, Text: str, MaxLength: int) -> str:
        if (MaxLength <= 0):
            return ""

        if (len(Text) <= MaxLength):
            return Text

        if (MaxLength == 1):
            return "…"

        return f"{Text[:MaxLength - 1]}…"

    def ChunkText(self, Text: str, ChunkSize: int = MAX_EMBED_FIELD_VALUE) -> list[str]:
        CleanText: str = Text.strip()
        if not CleanText:
            return []

        ChunksList   : list[str] = []
        RemainingText: str       = CleanText
        while RemainingText:
            if (len(RemainingText) <= ChunkSize):
                ChunksList.append(RemainingText)
                break

            SplitIndex: int = RemainingText.rfind("\n", 0, ChunkSize)
            if (SplitIndex <= 0):
                SplitIndex = RemainingText.rfind(" ", 0, ChunkSize)

            if (SplitIndex <= 0):
                SplitIndex = ChunkSize

            ChunkPart: str = RemainingText[:SplitIndex].rstrip()
            if not ChunkPart:
                ChunkPart  = RemainingText[:ChunkSize]
                SplitIndex = ChunkSize

            ChunksList.append(ChunkPart)
            RemainingText = RemainingText[SplitIndex:].lstrip()

        return ChunksList

    def RemainingEmbedBudget(self, EmbedInstance: Hikari.Embed, FieldTitle: str) -> int:
        ReservedLength: int = len(FOOTER_TEXT) + len(FieldTitle)
        return (MAX_EMBED_TOTAL_LENGTH - EmbedInstance.total_length() - ReservedLength)

    def FormatEntityEmbed(self, RecordData: dict[str, Typing.Any]) -> Hikari.Embed:
        NameText    : str          = str(RecordData.get("name") or RecordData.get("Name") or "Library Entry")
        CategoryText: str          = str(RecordData.get("Category") or RecordData.get("category") or "Mongoose Traveller Library")
        SourceText  : str          = str(RecordData.get("source") or RecordData.get("Source") or "Unknown")
        PageValue   : Typing.Any   = RecordData.get("page", RecordData.get("Page"))
        PageText    : str          = f"p. {PageValue}" if ((PageValue is not None) and bool(str(PageValue).strip())) else ""
        LocationText: str          = f" │ {PageText}" if PageText else ""
        EmbedTitle  : str          = self.TruncateText(NameText, MAX_EMBED_TITLE_LENGTH)
        ResultEmbed : Hikari.Embed = Hikari.Embed(title = EmbedTitle, description = f"**{CategoryText}** │ {SourceText}{LocationText}", color = Hikari.Color.from_int(COLOR_MGT2E_LOOKUP_EMBED))

        PreferredFields: list[str] = ["type", "cost", "tl", "weight", "damage", "range", "skill", "characteristics", "techLevel", "rating", "proficiency", "size", "crew", "passengers", "tons", "weapons", "traits"]
        AddedKeys      : set[str]  = set(EXCLUDED_FIELD_KEYS)

        for FieldName in PreferredFields:
            FieldValue: Typing.Any = RecordData.get(FieldName)
            if (FieldValue is None) or (len(ResultEmbed.fields) >= 20):
                continue

            FieldTitle: str = self.TruncateText(FieldName.replace("_", " ").title(), MAX_EMBED_FIELD_NAME)
            FieldText : str = self.FormatValue(FieldValue)
            FieldLimit: int = min(MAX_EMBED_FIELD_VALUE, self.RemainingEmbedBudget(ResultEmbed, FieldTitle))
            if FieldText and (FieldLimit > 0):
                ResultEmbed.add_field(name = FieldTitle, value = self.TruncateText(FieldText, FieldLimit), inline = True)
                AddedKeys.add(FieldName.lower())

        EntryValue : Typing.Any = RecordData.get("entries") or RecordData.get("Entries") or RecordData.get("description") or RecordData.get("Description")
        EntryText  : str        = self.FormatValue(EntryValue)
        EntryChunks: list[str]  = self.ChunkText(EntryText, MAX_EMBED_FIELD_VALUE)
        for ChunkIndex, ChunkValue in enumerate(EntryChunks):
            if (len(ResultEmbed.fields) >= MAX_EMBED_FIELD_COUNT):
                break

            FieldTitle: str = "Description" if (ChunkIndex == 0) else f"Description ({ChunkIndex + 1})"
            FieldLimit: int = min(MAX_EMBED_FIELD_VALUE, self.RemainingEmbedBudget(ResultEmbed, FieldTitle))
            if (FieldLimit <= 0):
                break

            ResultEmbed.add_field(name = FieldTitle, value = self.TruncateText(ChunkValue, FieldLimit), inline = False)

        for FieldName, FieldValue in RecordData.items():
            LowerKey: str = str(FieldName).lower()
            if (LowerKey in AddedKeys) or str(FieldName).startswith("_") or (len(ResultEmbed.fields) >= MAX_EMBED_FIELD_COUNT):
                continue

            FieldTitle: str = self.TruncateText(str(FieldName).replace("_", " ").title(), MAX_EMBED_FIELD_NAME)
            if not FieldTitle:
                continue

            FieldText : str = self.FormatValue(FieldValue)
            FieldLimit: int = min(MAX_EMBED_FIELD_VALUE, self.RemainingEmbedBudget(ResultEmbed, FieldTitle))
            if FieldText and (FieldLimit > 0):
                ResultEmbed.add_field(name = FieldTitle, value = self.TruncateText(FieldText, FieldLimit), inline = True)
                AddedKeys.add(LowerKey)

        ResultEmbed.set_footer(text = FOOTER_TEXT)
        return ResultEmbed

    def FormatValue(self, Value: Typing.Any, Depth: int = 0) -> str:
        if (Value is None) or (Depth > 3):
            return ""

        if isinstance(Value, bool):
            return "Yes" if Value else "No"

        if isinstance(Value, (str, int, float)):
            return str(Value).strip()

        if isinstance(Value, list):
            ValueParts: list[str] = [self.FormatValue(ItemValue, Depth + 1) for ItemValue in Value]
            return "\n".join([PartText for PartText in ValueParts if PartText])

        if isinstance(Value, dict):
            ValueParts = []
            for KeyName, ItemValue in Value.items():
                ItemText: str = self.FormatValue(ItemValue, Depth + 1)
                if ItemText:
                    KeyLabel: str = str(KeyName).replace("_", " ").title()
                    ValueParts.append(f"**{KeyLabel}:** {ItemText}")

            return "\n".join(ValueParts)

        return ""
