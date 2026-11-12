import typing                                  as Typing
import hikari                                  as Hikari
import miru                                    as Miru
import Common.Services.DiceService             as Dice
import Common.Services.TargetResolverService   as TargetResolver
import Boffn.Services.CharacterStateService    as CharacterState

COLOR_STANDARD_ROLL: int = 0x0030A6
COLOR_CRITICAL_HIT : int = 0x005E00
COLOR_CRITICAL_MISS: int = 0xA60000

class DND5EModeButton(Miru.Button):
    def __init__(self, ParentView: "DND5ERollView", Label: str) -> None:
        super().__init__(label = Label, style = Hikari.ButtonStyle.SECONDARY, row = 0)
        self.ParentView: DND5ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleModeToggle(Context)

class DND5EAdvantageButton(Miru.Button):
    def __init__(self, ParentView: "DND5ERollView", Label: str, Style: Hikari.ButtonStyle) -> None:
        super().__init__(label = Label, style = Style, row = 0)
        self.ParentView: DND5ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleAdvantageToggle(Context)

class DND5EFinalizeButton(Miru.Button):
    def __init__(self, ParentView: "DND5ERollView") -> None:
        super().__init__(label = "Roll d20", style = Hikari.ButtonStyle.PRIMARY, emoji = "🎲", row = 0)
        self.ParentView: DND5ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleFinalize(Context)

class DND5ETargetSelect(Miru.TextSelect):
    def __init__(self, ParentView: "DND5ERollView", Options: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Select Ability or Skill", options = Options[:25], row = 1)
        self.ParentView: DND5ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleTargetSelect(Context, self.values[0] if self.values else None)

class DND5ERollView(Miru.View):
    def __init__(self, StateService: CharacterState.CharacterStateService, CharacterRecord: dict[str, Typing.Any], DiceRoller: Typing.Optional[Dice.DiceRollerService] = None, InitialMode: str = "Check", SelectedQuery: Typing.Optional[str] = None, TargetDC: Typing.Optional[int] = None, AdvantageState: int = 0, SituationalBonus: int = 0, InvokerDiscordID: Typing.Optional[int] = None, TargetResolverInstance: Typing.Optional[TargetResolver.TargetResolverService] = None, CompletionCallback: Typing.Optional[Typing.Callable[[str, str], Typing.Awaitable[None]]] = None) -> None:
        super().__init__(timeout = 180.0)
        self.StateService      : CharacterState.CharacterStateService                  = StateService
        self.CharacterRecord   : dict[str, Typing.Any]                                 = CharacterRecord
        self.DiceRoller        : Dice.DiceRollerService                                = DiceRoller if (DiceRoller is not None) else Dice.DiceRollerService()
        self.RollMode          : str                                                   = "Save" if (InitialMode.lower() == "save") else "Check"
        self.SelectedQuery     : str                                                   = SelectedQuery if (SelectedQuery is not None) else ("dex" if (self.RollMode == "Save") else "perception")
        self.TargetDC          : Typing.Optional[int]                                  = TargetDC
        self.AdvantageState    : int                                                   = AdvantageState
        self.SituationalBonus  : int                                                   = SituationalBonus
        self.InvokerDiscordID  : Typing.Optional[int]                                  = InvokerDiscordID
        self.TargetResolver    : Typing.Optional[TargetResolver.TargetResolverService] = TargetResolverInstance
        self.CompletionCallback: Typing.Optional[Typing.Callable[[str, str], Typing.Awaitable[None]]] = CompletionCallback

        self.ModeButton: DND5EModeButton      = DND5EModeButton(self, f"Mode: {self.RollMode}")
        self.AdvButton : DND5EAdvantageButton = DND5EAdvantageButton(self, self.GetAdvantageLabel(), self.GetAdvantageStyle())
        self.add_item(self.ModeButton)
        self.add_item(self.AdvButton)
        self.add_item(DND5EFinalizeButton(self))
        self.BuildTargetSelect()

    def GetAdvantageLabel(self) -> str:
        if (self.AdvantageState > 0):
            return "✨ Advantage"

        if (self.AdvantageState < 0):
            return "⚡ Disadvantage"

        return "Normal Roll"

    def GetAdvantageStyle(self) -> Hikari.ButtonStyle:
        if (self.AdvantageState > 0):
            return Hikari.ButtonStyle.SUCCESS

        if (self.AdvantageState < 0):
            return Hikari.ButtonStyle.DANGER

        return Hikari.ButtonStyle.SECONDARY

    def BuildTargetSelect(self) -> None:
        DetailData: dict                   = self.CharacterRecord.get("DetailData", {})
        Options   : list[Miru.SelectOption] = []
        if (self.RollMode == "Save"):
            for AbilityKey in ("Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma"):
                AbilityTitle, SaveMod, IsProf = self.StateService.GetSavingThrowModifier(DetailData, AbilityKey)
                ModStr   : str  = f"{"+" if (SaveMod >= 0) else ""}{SaveMod}"
                ProfBadge: str  = " ★" if IsProf else ""
                IsDef    : bool = (AbilityKey.lower().startswith(self.SelectedQuery.lower()) or (self.SelectedQuery.lower() == AbilityKey[:3].lower()))
                Options.append(Miru.SelectOption(label = f"{AbilityTitle} Save ({ModStr}){ProfBadge}", value = AbilityKey.lower(), is_default = IsDef))

        else:
            for AbilityKey in ("Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma"):
                AbilityTitle, _, AbilityMod = self.StateService.GetAbilityModifier(DetailData, AbilityKey)
                ModStr = f"{"+" if (AbilityMod >= 0) else ""}{AbilityMod}"
                IsDef  = ((AbilityKey.lower() == self.SelectedQuery.lower()) or (AbilityKey[:3].lower() == self.SelectedQuery.lower()))
                Options.append(Miru.SelectOption(label = f"{AbilityTitle} Check ({ModStr})", value = AbilityKey.lower(), is_default = IsDef))

            for SkillKey in sorted(CharacterState.SKILL_ABILITY_MAPPING.keys()):
                SkillTitle, _, SkillMod, _ = self.StateService.GetSkillModifier(DetailData, SkillKey)
                ModStr = f"{"+" if (SkillMod >= 0) else ""}{SkillMod}"
                IsDef  = (SkillKey.lower() == self.SelectedQuery.lower())
                Options.append(Miru.SelectOption(label = f"{SkillTitle} ({ModStr})", value = SkillKey, is_default = IsDef))

        if (not any(Option.is_default for Option in Options)) and Options:
            Options[0].is_default = True
            self.SelectedQuery    = Options[0].value

        self.TargetMenu: DND5ETargetSelect = DND5ETargetSelect(self, Options[:25])
        self.add_item(self.TargetMenu)

    async def CheckAuthorization(self, Context: Miru.ViewContext) -> bool:
        if (self.InvokerDiscordID is not None) and (int(Context.user.id) != self.InvokerDiscordID):
            await Context.respond("Only the player who opened this interactive roll may modify or execute it.", flags = Hikari.MessageFlag.EPHEMERAL)
            return False

        if (self.TargetResolver is not None):
            IsValid, _, GuardMessage = await self.TargetResolver.ValidateActiveCharacter(Context.user.id, Context.channel_id)
            if not IsValid:
                await Context.respond(GuardMessage or "Select a Dungeons & Dragons character before using this control.", flags = Hikari.MessageFlag.EPHEMERAL)
                return False

        return True

    async def HandleModeToggle(self, Context: Miru.ViewContext) -> None:
        if not await self.CheckAuthorization(Context):
            return

        self.RollMode         = "Check" if (self.RollMode == "Save") else "Save"
        self.ModeButton.label = f"Mode: {self.RollMode}"
        self.remove_item(self.TargetMenu)
        self.BuildTargetSelect()
        await Context.edit_response(components = self)

    async def HandleAdvantageToggle(self, Context: Miru.ViewContext) -> None:
        if not await self.CheckAuthorization(Context):
            return

        if (self.AdvantageState == 0):
            self.AdvantageState = 1

        elif (self.AdvantageState > 0):
            self.AdvantageState = -1

        else:
            self.AdvantageState = 0

        self.AdvButton.label = self.GetAdvantageLabel()
        self.AdvButton.style = self.GetAdvantageStyle()
        await Context.edit_response(components = self)

    async def HandleTargetSelect(self, Context: Miru.ViewContext, SelectedValue: Typing.Optional[str]) -> None:
        if not await self.CheckAuthorization(Context):
            return

        if (SelectedValue is not None):
            self.SelectedQuery = SelectedValue

        for Option in self.TargetMenu.options:
            Option.is_default = (Option.value == self.SelectedQuery)

        await Context.edit_response(components = self)

    async def HandleFinalize(self, Context: Miru.ViewContext) -> None:
        if not await self.CheckAuthorization(Context):
            return

        DetailData   : dict = self.CharacterRecord.get("DetailData", {})
        CharacterName: str  = str(self.CharacterRecord.get("Name", "Hero"))
        if (self.RollMode == "Save"):
            AbilityTitle, BaseModifier, _ = self.StateService.GetSavingThrowModifier(DetailData, self.SelectedQuery)
            CheckLabel: str               = f"{AbilityTitle} Saving Throw"

        elif (self.SelectedQuery.lower() in CharacterState.ABILITY_ALIASES):
            AbilityTitle, _, BaseModifier = self.StateService.GetAbilityModifier(DetailData, self.SelectedQuery)
            if self.StateService.HasJackOfAllTrades(DetailData):
                BaseModifier += int(DetailData.get("ProficiencyBonus", 2)) // 2

            CheckLabel = f"{AbilityTitle} Check"

        else:
            SkillTitle, _, BaseModifier, _ = self.StateService.GetSkillModifier(DetailData, self.SelectedQuery)
            CheckLabel = f"{SkillTitle} Check"

        TotalMod    : int              = BaseModifier + self.SituationalBonus
        DicePart    : str              = "2d20kh1" if (self.AdvantageState > 0) else ("2d20kl1" if (self.AdvantageState < 0) else "1d20")
        Formula     : str              = f"{DicePart}{"+" if (TotalMod >= 0) else ""}{TotalMod}"
        Outcome     : Dice.RollOutcome = self.DiceRoller.EvaluateRoll(Formula)
        EmbedColor  : int              = COLOR_STANDARD_ROLL
        OutcomeBadge: str              = ""
        if Outcome.IsCriticalHit:
            EmbedColor = COLOR_CRITICAL_HIT

        elif Outcome.IsCriticalMiss:
            EmbedColor = COLOR_CRITICAL_MISS

        if (self.TargetDC is not None):
            Margin      : int  = Outcome.Total - self.TargetDC
            IsSuccess   : bool = ((Outcome.Total >= self.TargetDC) or Outcome.IsCriticalHit) and (not Outcome.IsCriticalMiss)
            EmbedColor         = COLOR_CRITICAL_HIT if IsSuccess else COLOR_CRITICAL_MISS
            StatusTag   : str  = "✅ **Success!**" if IsSuccess else "❌ **Failure!**"
            OutcomeBadge       = f"{StatusTag} (vs DC {self.TargetDC}, {"+" if (Margin >= 0) else ""}{Margin})"

        for ChildItem in self.children:
            if hasattr(ChildItem, "disabled"):
                ChildItem.disabled = True

        ResultEmbed: Hikari.Embed = Hikari.Embed(title = f"{CharacterName}: {CheckLabel}", description = f"{Outcome.Breakdown}\n\n# **{Outcome.Total}**", color = Hikari.Color.from_int(EmbedColor))
        if OutcomeBadge:
            ResultEmbed.add_field(name = "DC Comparison", value = OutcomeBadge, inline = False)

        ResultEmbed.set_footer(text = "Boffn │ Dungeons & Dragons Interactive Roll")
        await Context.edit_response(embed = ResultEmbed, components = self)
        if (self.CompletionCallback is not None):
            await self.CompletionCallback(CheckLabel, f"{Outcome.Breakdown} = **{Outcome.Total}**")
