import typing                              as Typing
import hikari                              as Hikari
import miru                                as Miru
import Common.Services.TargetResolverService as TargetResolver
import Beepr.Services.MGT2EStateService    as MGT2EState

COLOR_SUCCESS_EMBED: int = 0x005E00
COLOR_FAILURE_EMBED: int = 0xA60000

CORE_MGT2E_SKILLS: list[str] = ["Admin", "Advocate", "Animals", "Art", "Astrogation", "Athletics", "Broker", "Carouse", "Deception", "Diplomat", "Drive", "Electronics", "Engineer", "Explosives", "Flyer", "Gambler", "Gun Combat", "Gunner", "Heavy Weapons", "Investigate", "Leadership", "Mechanic", "Medic", "Melee", "Navigation", "Persuade", "Pilot", "Recon", "Science", "Stealth", "Streetwise", "Survival", "Tactics", "Vacc Suit"]

class MGT2EBoonButton(Miru.Button):
    def __init__(self, ParentView: "MGT2ERollView") -> None:
        super().__init__(label = "Boon / Bane", style = Hikari.ButtonStyle.SECONDARY, row = 0)
        self.ParentView: MGT2ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleBoonBane(Context, self)

class MGT2EFinalizeButton(Miru.Button):
    def __init__(self, ParentView: "MGT2ERollView") -> None:
        super().__init__(label = "Roll 2d6", style = Hikari.ButtonStyle.PRIMARY, emoji = "🎲", row = 0)
        self.ParentView: MGT2ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleFinalize(Context)

class MGT2EAttributeSelect(Miru.TextSelect):
    def __init__(self, ParentView: "MGT2ERollView", Options: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Select Characteristic", options = Options, row = 1)
        self.ParentView: MGT2ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleAttributeSelect(Context, self.values[0] if self.values else "Dexterity")

class MGT2ESkillSelect(Miru.TextSelect):
    def __init__(self, ParentView: "MGT2ERollView", Options: list[Miru.SelectOption]) -> None:
        super().__init__(placeholder = "Select Skill (Optional)", options = Options, row = 2)
        self.ParentView: MGT2ERollView = ParentView

    async def callback(self, Context: Miru.ViewContext) -> None:
        await self.ParentView.HandleSkillSelect(Context, self.values[0] if self.values else "__NONE__")

class MGT2ERollView(Miru.View):
    def __init__(self, StateService: MGT2EState.MGT2EStateService, CharacterRecord: dict[str, Typing.Any], SelectedSkill: Typing.Optional[str] = None, SelectedAttribute: Typing.Optional[str] = None, TargetDifficulty: int = MGT2EState.DEFAULT_DIFFICULTY_AVERAGE, InvokerDiscordID: Typing.Optional[int] = None, TargetResolverInstance: Typing.Optional[TargetResolver.TargetResolverService] = None, SituationalModifier: int = 0, CompletionCallback: Typing.Optional[Typing.Callable[[str, str], Typing.Awaitable[None]]] = None) -> None:
        super().__init__(timeout = 180.0)
        self.StateService       : MGT2EState.MGT2EStateService                   = StateService
        self.CharacterRecord    : dict[str, Typing.Any]                          = CharacterRecord
        self.SelectedSkill      : Typing.Optional[str]                           = SelectedSkill
        self.TargetDifficulty   : int                                            = TargetDifficulty
        self.InvokerDiscordID   : Typing.Optional[int]                           = InvokerDiscordID
        self.TargetResolver     : Typing.Optional[TargetResolver.TargetResolverService] = TargetResolverInstance
        self.SituationalModifier: int                                            = SituationalModifier
        self.CompletionCallback : Typing.Optional[Typing.Callable[[str, str], Typing.Awaitable[None]]] = CompletionCallback
        self.NetBoons           : int                                            = 0

        if (SelectedAttribute is not None):
            self.SelectedAttribute: str = self.StateService.NormalizeCharacteristicName(SelectedAttribute)

        elif (SelectedSkill is not None):
            self.SelectedAttribute = self.StateService.GetDefaultCharacteristicForSkill(SelectedSkill)

        else:
            self.SelectedAttribute = "Dexterity"

        self.BoonButton: MGT2EBoonButton = MGT2EBoonButton(self)
        self.add_item(self.BoonButton)
        self.add_item(MGT2EFinalizeButton(self))
        self.BuildAttributeSelect()
        if (SelectedSkill is None):
            self.BuildSkillSelect()

    def BuildAttributeSelect(self) -> None:
        DetailData     : dict           = self.CharacterRecord.get("DetailData", {})
        Characteristics: dict[str, int] = DetailData.get("Characteristics", {})
        SelectOptions  : list[Miru.SelectOption] = []
        for ShortName, FullName in [("STR", "Strength"), ("DEX", "Dexterity"), ("END", "Endurance"), ("INT", "Intelligence"), ("EDU", "Education"), ("SOC", "SocialStanding")]:
            ScoreValue   : int  = int(Characteristics.get(FullName, 7))
            ModifierValue: int  = self.StateService.CalculateCharacteristicModifier(ScoreValue)
            IsDefault    : bool = (FullName == self.SelectedAttribute)
            SelectOptions.append(Miru.SelectOption(label = f"{ShortName}: {ScoreValue} (DM: {"+" if (ModifierValue >= 0) else ""}{ModifierValue})", value = FullName, is_default = IsDefault))

        self.AttrMenu: MGT2EAttributeSelect = MGT2EAttributeSelect(self, SelectOptions)
        self.add_item(self.AttrMenu)

    def BuildSkillSelect(self) -> None:
        DetailData      : dict           = self.CharacterRecord.get("DetailData", {})
        SkillsDictionary: dict[str, int] = DetailData.get("Skills", {})
        SkillCandidates : list[str]      = []
        SeenLower       : set[str]       = set()
        for SkillKey in sorted(SkillsDictionary.keys()):
            if (SkillsDictionary.get(SkillKey, -3) >= 0) and (SkillKey.strip().lower() not in SeenLower):
                SkillCandidates.append(SkillKey)
                SeenLower.add(SkillKey.strip().lower())

        for BaseSkill in CORE_MGT2E_SKILLS:
            if (len(SkillCandidates) >= 24):
                break

            if (BaseSkill.lower() not in SeenLower):
                SkillCandidates.append(BaseSkill)
                SeenLower.add(BaseSkill.lower())

        SkillOptions: list[Miru.SelectOption] = [Miru.SelectOption(label = "Pure Characteristic (No Skill)", value = "__NONE__", is_default = (self.SelectedSkill is None))]
        for SkillName in SkillCandidates[:24]:
            ModifierValue: int  = self.StateService.GetSkillModifier(SkillsDictionary, SkillName)
            ModStr       : str  = f"{"+" if (ModifierValue >= 0) else ""}{ModifierValue}"
            IsDef        : bool = (self.SelectedSkill is not None) and (self.SelectedSkill.strip().lower() == SkillName.strip().lower())
            SkillOptions.append(Miru.SelectOption(label = f"{SkillName.title()} ({ModStr})"[:100], value = SkillName, is_default = IsDef))

        self.SkillMenu: MGT2ESkillSelect = MGT2ESkillSelect(self, SkillOptions)
        self.add_item(self.SkillMenu)

    async def CheckAuthorization(self, Context: Miru.ViewContext) -> bool:
        if (self.InvokerDiscordID is not None) and (int(Context.user.id) != self.InvokerDiscordID):
            await Context.respond("Only the player who opened this interactive roll may modify or execute it.", flags = Hikari.MessageFlag.EPHEMERAL)
            return False

        if (self.TargetResolver is not None):
            IsValid, _, GuardMessage = await self.TargetResolver.ValidateActiveCharacter(Context.user.id, Context.channel_id)
            if not IsValid:
                await Context.respond(GuardMessage or "Select a Mongoose Traveller character before using this control.", flags = Hikari.MessageFlag.EPHEMERAL)
                return False

        return True

    async def HandleBoonBane(self, Context: Miru.ViewContext, Button: MGT2EBoonButton) -> None:
        if not await self.CheckAuthorization(Context):
            return

        if (self.NetBoons == 0):
            self.NetBoons = 1
            Button.label  = "✨ Boon (+1)"
            Button.style  = Hikari.ButtonStyle.SUCCESS

        elif (self.NetBoons == 1):
            self.NetBoons = -1
            Button.label  = "⚡ Bane (-1)"
            Button.style  = Hikari.ButtonStyle.DANGER

        else:
            self.NetBoons = 0
            Button.label  = "Boon / Bane"
            Button.style  = Hikari.ButtonStyle.SECONDARY

        await Context.edit_response(components = self)

    async def HandleAttributeSelect(self, Context: Miru.ViewContext, SelectedValue: str) -> None:
        if not await self.CheckAuthorization(Context):
            return

        self.SelectedAttribute = SelectedValue
        for Option in self.AttrMenu.options:
            Option.is_default = (Option.value == SelectedValue)

        await Context.edit_response(components = self)

    async def HandleSkillSelect(self, Context: Miru.ViewContext, SelectedValue: str) -> None:
        if not await self.CheckAuthorization(Context):
            return

        if (SelectedValue == "__NONE__"):
            self.SelectedSkill = None

        else:
            self.SelectedSkill     = SelectedValue
            self.SelectedAttribute = self.StateService.GetDefaultCharacteristicForSkill(SelectedValue)
            for AttrOption in self.AttrMenu.options:
                AttrOption.is_default = (AttrOption.value == self.SelectedAttribute)

        for Option in self.SkillMenu.options:
            Option.is_default = (Option.value == SelectedValue)

        await Context.edit_response(components = self)

    async def HandleFinalize(self, Context: Miru.ViewContext) -> None:
        if not await self.CheckAuthorization(Context):
            return

        DetailData     : dict           = self.CharacterRecord.get("DetailData", {})
        Characteristics: dict[str, int] = DetailData.get("Characteristics", {})
        Skills         : dict[str, int] = DetailData.get("Skills", {})
        CharacterName  : str            = str(self.CharacterRecord.get("Name", "Traveller"))
        StatScore      : int            = int(Characteristics.get(self.SelectedAttribute, 7))
        StatDM         : int            = self.StateService.CalculateCharacteristicModifier(StatScore)
        SkillModifier  : int            = self.StateService.GetSkillModifier(Skills, self.SelectedSkill) if self.SelectedSkill else 0
        TotalModifier  : int            = StatDM + SkillModifier + self.SituationalModifier
        RollOutcome    : MGT2EState.MGT2ERollOutcome = self.StateService.EvaluateRoll(Modifier = TotalModifier, NetBoons = self.NetBoons, TargetDifficulty = self.TargetDifficulty)

        for ChildItem in self.children:
            if hasattr(ChildItem, "disabled"):
                ChildItem.disabled = True

        CheckTitle : str          = f"{self.SelectedSkill.title()} ({self.SelectedAttribute[:3].upper()})" if self.SelectedSkill else f"{self.SelectedAttribute} Check"
        EmbedColor : int          = COLOR_SUCCESS_EMBED if RollOutcome.IsSuccess else COLOR_FAILURE_EMBED
        ResultEmbed: Hikari.Embed = Hikari.Embed(title = f"{CharacterName}: {CheckTitle}", color = Hikari.Color.from_int(EmbedColor))
        ResultEmbed.add_field(name = "Result", value = RollOutcome.BreakdownString, inline = False)
        ResultEmbed.add_field(name = "Outcome", value = f"**{RollOutcome.OutcomeDescription}**", inline = False)
        ResultEmbed.set_footer(text = "Beepr │ Mongoose Traveller Interactive Roll")

        await Context.edit_response(embed = ResultEmbed, components = self)
        if (self.CompletionCallback is not None):
            Badge: str = "✅ Success" if RollOutcome.IsSuccess else "❌ Failure"
            await self.CompletionCallback(CheckTitle, f"**{RollOutcome.Total}** (Effect `{RollOutcome.Effect:+d}`) — {Badge}")
