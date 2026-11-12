import typing                       as Typing
import d20                          as D20Library
import arc                          as Arc
import hikari                       as Hikari
import Common.Services.DiceService  as Dice

COLOR_STANDARD_ROLL: int = 0x0030A6
COLOR_CRITICAL_HIT : int = 0x005E00
COLOR_CRITICAL_MISS: int = 0xA60000

Plugin: Arc.GatewayPlugin = Arc.GatewayPlugin("BoffnDiceCommands")

@Plugin.include
@Arc.slash_command("roll", "Roll dice using standard d20 notation (supports repeat count and comments).")
async def RollCommand(Context: Arc.GatewayContext, Formula: Arc.Option[str, Arc.StrParams("Dice formula (e.g. 1d20+5, 2d6+3).", name = "formula")], Count: Arc.Option[int, Arc.IntParams("Number of times to roll (1-50).", name = "count", min = 1, max = Dice.MAXIMUM_REPEAT_COUNT)] = 1, Advantage: Arc.Option[str, Arc.StrParams("Roll mode.", name = "advantage", choices = ["Normal", "Advantage", "Disadvantage"])] = "Normal", Comment: Arc.Option[Typing.Optional[str], Arc.StrParams("Optional roll label or comment.", name = "comment")] = None, DiceRoller: Dice.DiceRollerService = Arc.inject()) -> None:
    ForcedAdv: D20Library.AdvType = D20Library.AdvType.ADV if (Advantage == "Advantage") else (D20Library.AdvType.DIS if (Advantage == "Disadvantage") else D20Library.AdvType.NONE)
    try:
        if (Count <= 1):
            Outcome   : Dice.RollOutcome = DiceRoller.EvaluateRoll(Formula, ForcedAdvantage = ForcedAdv)
            EmbedColor: int              = COLOR_CRITICAL_HIT if Outcome.IsCriticalHit else (COLOR_CRITICAL_MISS if Outcome.IsCriticalMiss else COLOR_STANDARD_ROLL)
            TitleStr  : str              = f"{Context.author.username}: {Comment}" if Comment else f"{Context.author.username} rolled {Outcome.Expression}"
            Embed     : Hikari.Embed     = Hikari.Embed(title = TitleStr, description = f"{Outcome.Breakdown}\n\n# **{Outcome.Total}**", color = Hikari.Color.from_int(EmbedColor))
            Embed.set_footer(text = "Boffn │ Dungeons & Dragons Dice Engine")
            await Context.respond(embed = Embed)
            return

        Outcomes   : list[Dice.RollOutcome] = DiceRoller.EvaluateMultipleRolls(Formula, ForcedAdvantage = ForcedAdv, Count = Count)
        ResultLines: list[str]              = [f"`{Index:>2}.` {Item.Breakdown} = **{Item.Total}**" for Index, Item in enumerate(Outcomes, 1)]
        GrandTotal : int                    = sum(Item.Total for Item in Outcomes)
        TitleStr                            = f"{Context.author.username}: {Comment} ({Count}x)" if Comment else f"{Context.author.username} rolled {Count}x {Formula}"
        Embed                               = Hikari.Embed(title = TitleStr, description = "\n".join(ResultLines)[:3900] + f"\n\n**Total:** {GrandTotal}", color = Hikari.Color.from_int(COLOR_STANDARD_ROLL))
        Embed.set_footer(text = "Boffn │ Dungeons & Dragons Dice Engine")
        await Context.respond(embed = Embed)

    except Exception as EvalError:
        await Context.respond(f"Invalid dice expression `{Formula}`: {str(EvalError)}", flags = Hikari.MessageFlag.EPHEMERAL)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
