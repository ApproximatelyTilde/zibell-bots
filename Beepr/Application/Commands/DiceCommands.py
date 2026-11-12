import typing                             as Typing
import arc                                as Arc
import hikari                             as Hikari
import Beepr.Services.MGT2EStateService   as MGT2EState
import Common.Services.DiceService        as Dice

COLOR_SUCCESS_EMBED: int = 0x005E00
COLOR_FAILURE_EMBED: int = 0xA60000
COLOR_ERROR_EMBED  : int = 0xA60000

Plugin: Arc.GatewayPlugin = Arc.GatewayPlugin("BeeprDiceCommands")

@Plugin.include
@Arc.slash_command("roll", "Roll Mongoose Traveller 2d6 (or custom dice formula).")
async def RollCommand(Context: Arc.GatewayContext, Formula: Arc.Option[str, Arc.StrParams("Dice formula (e.g. 2d6, 3d6).", name = "formula")] = "2d6", Difficulty: Arc.Option[int, Arc.IntParams("Target difficulty (default 8).", name = "difficulty")] = MGT2EState.DEFAULT_DIFFICULTY_AVERAGE, Modifier: Arc.Option[int, Arc.IntParams("Flat modifier added to roll.", name = "modifier")] = 0, Boon: Arc.Option[bool, Arc.BoolParams("Roll with Boon (mutually exclusive with Bane).", name = "boon")] = False, Bane: Arc.Option[bool, Arc.BoolParams("Roll with Bane (mutually exclusive with Boon).", name = "bane")] = False, Comment: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional roll label or note.", name = "comment")] = None, StateService: MGT2EState.MGT2EStateService = Arc.inject(), DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    if Boon and Bane:
        ErrorEmbed: Hikari.Embed = Hikari.Embed(title = "Invalid Options", description = "Cannot enable both `boon` and `bane` on the same roll.", color = Hikari.Color.from_int(COLOR_ERROR_EMBED))
        await Context.respond(embed = ErrorEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
        return

    CleanFormula: str = Formula.strip().lower()
    if (CleanFormula == "2d6") or (CleanFormula == ""):
        NetBoons: int                          = 1 if Boon else (-1 if Bane else 0)
        Outcome : MGT2EState.MGT2ERollOutcome  = StateService.EvaluateRoll(Modifier = Modifier, NetBoons = NetBoons, TargetDifficulty = Difficulty)
        TitleStr: str                          = f"{Context.author.username}: {Comment}" if Comment else f"{Context.author.username} rolled {Outcome.RawFormula}"
        ColorVal: int                          = COLOR_SUCCESS_EMBED if Outcome.IsSuccess else COLOR_FAILURE_EMBED
        Embed   : Hikari.Embed                 = Hikari.Embed(title = TitleStr, color = Hikari.Color.from_int(ColorVal))
        Embed.add_field(name = "Result", value = Outcome.BreakdownString, inline = False)
        Embed.add_field(name = "Outcome", value = f"**{Outcome.OutcomeDescription}**", inline = False)
        Embed.set_footer(text = "Beepr │ Mongoose Traveller Dice Engine")
        await Context.respond(embed = Embed)
        return

    try:
        GenericFormula: str              = f"{Formula.strip()}{"+" if (Modifier >= 0) else ""}{Modifier}" if (Modifier != 0) else Formula.strip()
        GenericOutcome: Dice.RollOutcome = DiceRoller.EvaluateRoll(GenericFormula)
        TitleStr                         = f"{Context.author.username}: {Comment}" if Comment else f"{Context.author.username} rolled {Formula.strip()}"
        Embed                            = Hikari.Embed(title = TitleStr, description = f"{GenericOutcome.Breakdown}\n\n# **{GenericOutcome.Total}**", color = Hikari.Color.from_int(0x005E5E))
        Embed.set_footer(text = "Beepr │ Mongoose Traveller Dice Engine")
        await Context.respond(embed = Embed)

    except Exception as EvalError:
        await Context.respond(f"Invalid dice expression `{Formula}`: {str(EvalError)}", flags = Hikari.MessageFlag.EPHEMERAL)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
