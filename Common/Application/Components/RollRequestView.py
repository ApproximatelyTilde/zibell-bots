import typing                                    as Typing
import hikari                                    as Hikari
import miru                                      as Miru
import pydantic                                  as Pydantic
import Common.Decorators.AuthorizationDecorators as AuthorizationDecorators
import Common.Services.EncounterManagerService   as EncounterManager
import Common.Services.TargetResolverService     as TargetResolver

class RollRequestSlot(Pydantic.BaseModel):
    model_config = Pydantic.ConfigDict(arbitrary_types_allowed = True)

    SlotID         : str
    DisplayName    : str
    AllowedUserID  : Typing.Optional[str]                             = None
    StrictUserOnly : bool                                             = False
    Combatant      : Typing.Optional[EncounterManager.CombatantEntry] = None
    CharacterRecord: Typing.Optional[dict[str, Typing.Any]]           = None
    IsCompleted    : bool                                             = False
    ResultSummary  : str                                              = ""

RollSummaryFunction = Typing.Callable[[Typing.Any], str]
CustomizeViewFactory = Typing.Callable[[dict[str, Typing.Any], int, Typing.Callable[[str, str], Typing.Awaitable[None]]], tuple[Miru.View, str]]

class RollRequestSlotButton(Miru.Button):
    def __init__(self, Slot: RollRequestSlot, ParentView: "RollRequestView", RowIndex: int) -> None:
        LabelText : str                = (f"Roll ({Slot.DisplayName})" if (not Slot.IsCompleted) else f"Rolled ({Slot.DisplayName})")[:80]
        StyleValue: Hikari.ButtonStyle = Hikari.ButtonStyle.SUCCESS if Slot.IsCompleted else Hikari.ButtonStyle.PRIMARY
        super().__init__(label = LabelText, style = StyleValue, emoji = "✅" if Slot.IsCompleted else "🎲", disabled = Slot.IsCompleted, row = RowIndex)
        self.SlotID    : str             = Slot.SlotID
        self.ParentView: RollRequestView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleSlotButtonClick(Context, self.SlotID)

class OpenRollButton(Miru.Button):
    def __init__(self, ParentView: "RollRequestView") -> None:
        super().__init__(label = "Roll", style = Hikari.ButtonStyle.PRIMARY, emoji = "🎲", row = 0)
        self.ParentView: RollRequestView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleOpenRoll(Context)

class OpenCustomizeButton(Miru.Button):
    def __init__(self, ParentView: "RollRequestView") -> None:
        super().__init__(label = "Customize & Roll", style = Hikari.ButtonStyle.SECONDARY, emoji = "⚙️", row = 0)
        self.ParentView: RollRequestView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleOpenCustomize(Context)

class RollRequestView(Miru.View):
    def __init__(self, TitleText: str, ModifierDescription: str, RequesterName: str, TargetResolverInstance: TargetResolver.TargetResolverService, RollSummaryCallback: RollSummaryFunction, AccentColor: int = 0x0030A6, FooterLabel: str = "zibell-bots │ GM Roll Request", TargetSlots: Typing.Optional[list[RollRequestSlot]] = None, CustomizeFactory: Typing.Optional[CustomizeViewFactory] = None, MiruClient: Typing.Optional[Miru.Client] = None) -> None:
        super().__init__(timeout = 600.0)
        self.TitleText                : str                                    = TitleText
        self.ModifierDescription      : str                                    = ModifierDescription
        self.RequesterName            : str                                    = RequesterName
        self.TargetResolver           : TargetResolver.TargetResolverService   = TargetResolverInstance
        self.RollSummaryCallback      : RollSummaryFunction                    = RollSummaryCallback
        self.AccentColor              : int                                    = AccentColor
        self.FooterLabel              : str                                    = FooterLabel
        self.TargetSlots              : list[RollRequestSlot]                  = list(TargetSlots) if (TargetSlots is not None) else []
        self.CustomizeFactory         : Typing.Optional[CustomizeViewFactory]  = CustomizeFactory
        self.MiruClient               : Typing.Optional[Miru.Client]           = MiruClient
        self.OpenResults              : list[str]                              = []
        self.CompletedOpenCharacterIDs: set[str]                               = set()
        self.RequestMessage           : Typing.Optional[Hikari.PartialMessage] = None
        self.RebuildControls()

    def RebuildControls(self) -> None:
        self.clear_items()
        if not self.TargetSlots:
            self.add_item(OpenRollButton(self))
            if (self.CustomizeFactory is not None):
                self.add_item(OpenCustomizeButton(self))

            return

        for Index, Slot in enumerate(self.TargetSlots[:20]):
            self.add_item(RollRequestSlotButton(Slot, self, Index // 5))

    def BuildRequestEmbed(self) -> Hikari.Embed:
        RequestEmbed: Hikari.Embed = Hikari.Embed(title = self.TitleText, description = f"Requested by **{self.RequesterName}**\n{self.ModifierDescription}", color = Hikari.Color.from_int(self.AccentColor))
        if self.TargetSlots:
            SlotLines: list[str] = []
            for Slot in self.TargetSlots:
                if Slot.IsCompleted:
                    SlotLines.append(f"✅ **{Slot.DisplayName}** — {Slot.ResultSummary}")

                else:
                    SlotLines.append(f"⏳ **{Slot.DisplayName}** — *Waiting for roll…*")

            RequestEmbed.add_field(name = "Targeted Characters", value = "\n".join(SlotLines)[:1020], inline = False)

        elif self.OpenResults:
            RequestEmbed.add_field(name = "Roll Results", value = "\n".join(self.OpenResults)[:1020], inline = False)

        else:
            RequestEmbed.add_field(name = "Roll Results", value = "*Click **Roll** below using your active character.*", inline = False)

        RequestEmbed.set_footer(text = self.FooterLabel)
        return RequestEmbed

    async def HandleSlotButtonClick(self, Context: Miru.ViewContext, SlotID: str) -> None:
        TargetSlot: Typing.Optional[RollRequestSlot] = next((Slot for Slot in self.TargetSlots if (Slot.SlotID == SlotID)), None)
        if (TargetSlot is None) or TargetSlot.IsCompleted:
            await Context.respond("This roll slot has already been completed.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        CallerIDStr: str        = str(Context.user.id)
        Cache      : Typing.Any = getattr(Context.client.app, "cache", None)
        IsDM       : bool       = AuthorizationDecorators.IsMemberDungeonMasterOrMacroMaster(Context.member, Context.get_guild(), Context.guild_id, Cache)

        if TargetSlot.StrictUserOnly:
            if (TargetSlot.AllowedUserID != CallerIDStr):
                await Context.respond(f"Only the mentioned player may roll for **{TargetSlot.DisplayName}**.", flags = Hikari.MessageFlag.EPHEMERAL)
                return

        elif (TargetSlot.AllowedUserID is not None):
            if (TargetSlot.AllowedUserID != CallerIDStr) and (not IsDM):
                await Context.respond(f"Only **{TargetSlot.DisplayName}**'s controller or a DM/GM may click this roll.", flags = Hikari.MessageFlag.EPHEMERAL)
                return

        elif not IsDM:
            await Context.respond("Only a DM/GM may roll for uncontrolled entities.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if (TargetSlot.CharacterRecord is None) and ((TargetSlot.AllowedUserID == CallerIDStr) or TargetSlot.StrictUserOnly):
            IsValid, FreshRecord, GuardMessage = await self.TargetResolver.ValidateActiveCharacter(Context.user.id, Context.channel_id)
            if not IsValid:
                await Context.respond(GuardMessage or "Select a matching character before rolling.", flags = Hikari.MessageFlag.EPHEMERAL)
                return

            TargetSlot.CharacterRecord = FreshRecord

        RecordSource: Typing.Any = TargetSlot.CharacterRecord if (TargetSlot.CharacterRecord is not None) else TargetSlot.Combatant
        TargetSlot.ResultSummary = self.RollSummaryCallback(RecordSource)
        TargetSlot.IsCompleted   = True
        self.RebuildControls()
        await Context.edit_response(embed = self.BuildRequestEmbed(), components = self)

    async def HandleOpenRoll(self, Context: Miru.ViewContext) -> None:
        IsValid, ActiveRecord, GuardMessage = await self.TargetResolver.ValidateActiveCharacter(Context.user.id, Context.channel_id)
        if (not IsValid) or (ActiveRecord is None):
            await Context.respond(GuardMessage or "You do not have an active character selected.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        CharacterID  : str = str(ActiveRecord.get("ID", Context.user.id))
        CharacterName: str = str(ActiveRecord.get("Name", Context.user.username))
        if (CharacterID in self.CompletedOpenCharacterIDs):
            await Context.respond(f"**{CharacterName}** has already rolled for this request.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        SummaryText: str = self.RollSummaryCallback(ActiveRecord)
        self.CompletedOpenCharacterIDs.add(CharacterID)
        self.OpenResults.append(f"✅ **{CharacterName}** — {SummaryText}")
        await Context.edit_response(embed = self.BuildRequestEmbed(), components = self)

    async def HandleOpenCustomize(self, Context: Miru.ViewContext) -> None:
        if (self.CustomizeFactory is None):
            return

        IsValid, ActiveRecord, GuardMessage = await self.TargetResolver.ValidateActiveCharacter(Context.user.id, Context.channel_id)
        if (not IsValid) or (ActiveRecord is None):
            await Context.respond(GuardMessage or "You do not have an active character selected.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        CharacterID  : str = str(ActiveRecord.get("ID", Context.user.id))
        CharacterName: str = str(ActiveRecord.get("Name", Context.user.username))

        async def OnComplete(CheckLabel: str, SummaryLine: str) -> None:
            if (CharacterID not in self.CompletedOpenCharacterIDs):
                self.CompletedOpenCharacterIDs.add(CharacterID)
                self.OpenResults.append(f"✅ **{CharacterName}** (*{CheckLabel}*) — {SummaryLine}")
                if (self.RequestMessage is not None):
                    await Context.client.app.rest.edit_message(self.RequestMessage.channel_id, self.RequestMessage.id, embed = self.BuildRequestEmbed(), components = self)

        CustomView, PromptText = self.CustomizeFactory(ActiveRecord, int(Context.user.id), OnComplete)
        ResponseProxy: Typing.Any = await Context.respond(content = PromptText, components = CustomView, flags = Hikari.MessageFlag.EPHEMERAL)
        if (self.MiruClient is not None):
            BoundMessage: Typing.Any = await ResponseProxy.message() if hasattr(ResponseProxy, "message") else ResponseProxy
            self.MiruClient.start_view(CustomView, bind_to = BoundMessage)
