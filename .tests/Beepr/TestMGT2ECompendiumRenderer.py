import typing                                  as Typing
import hikari                                  as Hikari
import Beepr.Services.MGT2ECompendiumRenderer as MGT2ERenderer

class TestMGT2ECompendiumRenderer:
    def TestFormatEntityEmbedChunksLongDescriptionWithinDiscordLimits(self) -> None:
        RendererInstance: MGT2ERenderer.MGT2ECompendiumRenderer = MGT2ERenderer.MGT2ECompendiumRenderer()
        LongParagraph   : str                                   = ("Traveller jump drive calibration requires careful astrogation checks. " * 90).strip()
        RecordData      : dict[str, Typing.Any]                 = {
            "name"    : "Jump Drive Operations",
            "Category": "Rules",
            "source"  : "CRB",
            "page"    : 148,
            "entries" : [LongParagraph]
        }

        EmbedResult: Hikari.Embed = RendererInstance.FormatEntityEmbed(RecordData)
        assert (EmbedResult.total_length() <= 6000)
        assert (len(EmbedResult.fields) >= 2)
        assert (EmbedResult.fields[0].name == "Description")
        assert (EmbedResult.fields[1].name == "Description (2)")
        for FieldItem in EmbedResult.fields:
            assert (len(str(FieldItem.value)) <= 1024)

    def TestFormatEntityEmbedExcludesDuplicateMetadataKeys(self) -> None:
        RendererInstance: MGT2ERenderer.MGT2ECompendiumRenderer = MGT2ERenderer.MGT2ECompendiumRenderer()
        RecordData      : dict[str, Typing.Any]                 = {
            "name"       : "Scout/Courier",
            "Name"       : "Scout/Courier",
            "source"     : "CRB",
            "Source"     : "CRB",
            "page"       : 170,
            "Page"       : 170,
            "Category"   : "Spacecraft",
            "Versions"   : [{"Source": "CRB", "Data": {}}],
            "entries"    : ["Standard 100-ton scout vessel."],
            "Entries"    : ["Duplicate entries key."],
            "description": "Duplicate description key.",
            "Description": "Duplicate capitalized description key.",
            "tl"         : 12,
            "tons"       : 100
        }

        EmbedResult: Hikari.Embed = RendererInstance.FormatEntityEmbed(RecordData)
        FieldNames : list[str]     = [str(FieldItem.name) for FieldItem in EmbedResult.fields]
        assert ("Tl" in FieldNames)
        assert ("Tons" in FieldNames)
        assert (FieldNames.count("Description") == 1)
        assert ("Name" not in FieldNames)
        assert ("Source" not in FieldNames)
        assert ("Page" not in FieldNames)
        assert ("Entries" not in FieldNames)
        assert ("Category" not in FieldNames)
        assert ("Versions" not in FieldNames)

    def TestFormatEntityEmbedHandlesNestedValuesAndTruncation(self) -> None:
        RendererInstance: MGT2ERenderer.MGT2ECompendiumRenderer = MGT2ERenderer.MGT2ECompendiumRenderer()
        RecordData      : dict[str, Typing.Any]                 = {
            "name"   : "Battle Dress",
            "source" : "CSC",
            "powered": True,
            "stealth": False,
            "stats"  : {"armor": 18, "weight_kg": 40},
            "traits" : ["Sealed", "Vacuum Rated", None],
            "empty"  : ""
        }

        EmbedResult: Hikari.Embed = RendererInstance.FormatEntityEmbed(RecordData)
        FieldMap   : dict[str, str] = {str(FieldItem.name): str(FieldItem.value) for FieldItem in EmbedResult.fields}
        assert (FieldMap["Powered"] == "Yes")
        assert (FieldMap["Stealth"] == "No")
        assert ("**Armor:** 18" in FieldMap["Stats"])
        assert ("Sealed\nVacuum Rated" == FieldMap["Traits"])
        assert ("Empty" not in FieldMap)
        assert (RendererInstance.TruncateText("abcdef", 4) == "abc…")
