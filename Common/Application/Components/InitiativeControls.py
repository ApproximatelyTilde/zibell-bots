import typing                                    as Typing
import hikari                                    as Hikari
import miru                                      as Miru
import Common.Decorators.AuthorizationDecorators as AuthorizationDecorators
import Common.Services.EncounterManagerService   as EncounterManager

class PopcornTargetSelect(Miru.TextSelect):
    def __init__(self, ParentView: "InitiativeControlsView", OptionsList: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Pass Turn To…", options = OptionsList[:25], row = 0)
        self.ParentView: InitiativeControlsView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await self.ParentView.EncounterManager.GetOrLoadEncounterAsync(self.ParentView.ChannelID)
        if (Encounter is None):
            await Context.respond("No active combat encounter found in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        ActiveCombatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.GetActiveCombatant()
        CallerID       : str                                              = str(Context.user.id)
        Cache          : Typing.Any                                       = getattr(Context.client.app, "cache", None)
        IsDM           : bool                                             = AuthorizationDecorators.IsMemberDungeonMasterOrMacroMaster(Context.member, Context.get_guild(), Context.guild_id, Cache)

        if (ActiveCombatant is not None) and (ActiveCombatant.ControllerDiscordID is not None) and (ActiveCombatant.ControllerDiscordID != CallerID) and (not IsDM):
            await Context.respond(f"Only **{ActiveCombatant.Name}**'s controller or a DM/GM may pass the turn.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        SelectedID: str = self.values[0]
        TargetCombatant, _, RoundWrapped = Encounter.PassTurn(SelectedID)
        if (TargetCombatant is None):
            await Context.respond("Could not pass turn to that combatant (already acted this round).", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        await self.ParentView.EncounterManager.SaveEncounterAsync(self.ParentView.ChannelID)
        UpdatedView : InitiativeControlsView = InitiativeControlsView(self.ParentView.EncounterManager, self.ParentView.ChannelID, MiruClient = self.ParentView.MiruClient)
        UpdatedEmbed: Hikari.Embed           = self.ParentView.EncounterManager.FormatEncounterEmbed(Encounter, ViewerDiscordID = CallerID, IsDungeonMaster = IsDM)

        ContentText: Typing.Optional[str] = None
        if (TargetCombatant.ControllerDiscordID is not None):
            RoundNote: str = f" (New Round {Encounter.RoundNumber}!)" if RoundWrapped else ""
            ContentText    = f"<@{TargetCombatant.ControllerDiscordID}>, it's **{TargetCombatant.Name}**'s turn!{RoundNote}"

        self.ParentView.stop()
        await Context.edit_response(content = ContentText, embed = UpdatedEmbed, components = UpdatedView)
        if (self.ParentView.MiruClient is not None):
            self.ParentView.MiruClient.start_view(UpdatedView, bind_to = Context.message)

class TurnPreviousButton(Miru.Button):
    def __init__(self, ParentView: "InitiativeControlsView") -> None:
        super().__init__(label = "Prev", style = Hikari.ButtonStyle.SECONDARY, emoji = "◀️", row = 0)
        self.ParentView: InitiativeControlsView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandlePreviousTurn(Context)

class TurnNextButton(Miru.Button):
    def __init__(self, ParentView: "InitiativeControlsView") -> None:
        super().__init__(label = "Next", style = Hikari.ButtonStyle.PRIMARY, emoji = "▶️", row = 0)
        self.ParentView: InitiativeControlsView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleNextTurn(Context)

class CombatEndButton(Miru.Button):
    def __init__(self, ParentView: "InitiativeControlsView", RowIndex: int = 0) -> None:
        super().__init__(label = "End", style = Hikari.ButtonStyle.DANGER, emoji = "⏹️", row = RowIndex)
        self.ParentView: InitiativeControlsView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleEndCombat(Context)

class InitiativeControlsView(Miru.View):
    def __init__(self, EncounterManagerInstance: EncounterManager.EncounterManagerService, ChannelID: int | str, MiruClient: Typing.Optional[Miru.Client] = None) -> None:
        super().__init__(timeout = 300.0)
        self.EncounterManager: EncounterManager.EncounterManagerService = EncounterManagerInstance
        self.ChannelID       : str                                      = str(ChannelID)
        self.MiruClient      : Typing.Optional[Miru.Client]             = MiruClient
        Encounter            : Typing.Optional[EncounterManager.CombatEncounter] = self.EncounterManager.GetEncounter(self.ChannelID)

        if (Encounter is not None) and (Encounter.InitiativeMode == "Popcorn"):
            RemainingList: list[EncounterManager.CombatantEntry] = Encounter.GetRemainingCombatants()
            SelectOptions: list[Miru.SelectOption]               = [Miru.SelectOption(label = Combatant.Name[:100], value = Combatant.ID) for Combatant in RemainingList[:25]]
            if SelectOptions:
                self.add_item(PopcornTargetSelect(self, SelectOptions))

            self.add_item(CombatEndButton(self, RowIndex = 1))

        else:
            self.add_item(TurnPreviousButton(self))
            self.add_item(TurnNextButton(self))
            self.add_item(CombatEndButton(self, RowIndex = 0))

    async def HandlePreviousTurn(self, Context: Miru.ViewContext) -> None:
        Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await self.EncounterManager.GetOrLoadEncounterAsync(self.ChannelID)
        if (Encounter is None):
            await Context.respond("No active combat encounter found in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        Encounter.PreviousTurn()
        await self.EncounterManager.SaveEncounterAsync(self.ChannelID)
        UpdatedEmbed: Hikari.Embed = self.EncounterManager.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.user.id))
        await Context.edit_response(embed = UpdatedEmbed, components = self)

    async def HandleNextTurn(self, Context: Miru.ViewContext) -> None:
        Encounter: Typing.Optional[EncounterManager.CombatEncounter] = await self.EncounterManager.GetOrLoadEncounterAsync(self.ChannelID)
        if (Encounter is None):
            await Context.respond("No active combat encounter found in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        Encounter.AdvanceTurn()
        await self.EncounterManager.SaveEncounterAsync(self.ChannelID)
        UpdatedEmbed: Hikari.Embed = self.EncounterManager.FormatEncounterEmbed(Encounter, ViewerDiscordID = str(Context.user.id))
        await Context.edit_response(embed = UpdatedEmbed, components = self)

    async def HandleEndCombat(self, Context: Miru.ViewContext) -> None:
        EndedEncounter: Typing.Optional[EncounterManager.CombatEncounter] = await self.EncounterManager.EndEncounterAsync(self.ChannelID)
        if (EndedEncounter is None):
            await Context.respond("No active combat encounter found in this channel.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        for ChildControl in self.children:
            if hasattr(ChildControl, "disabled"):
                ChildControl.disabled = True

        EndEmbed: Hikari.Embed = self.EncounterManager.FormatEncounterEmbed(EndedEncounter)
        await Context.edit_response(embed = EndEmbed, components = self)
