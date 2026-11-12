import typing                                      as Typing
import arc                                         as Arc
import hikari                                      as Hikari
import Common.Services.RateLimitService            as RateLimit
import Common.Decorators.AuthorizationDecorators   as AuthorizationDecorators

COLOR_RATE_LIMIT_EMBED: int = 0xA60000

class RateLimitExceeded(Arc.ArcError):
    def __init__(self, WaitSeconds: float, Category: str = "Standard") -> None:
        self.WaitSeconds: float = WaitSeconds
        self.Category   : str   = Category
        super().__init__(f"Rate limit exceeded. Try again in {WaitSeconds:.1f}s.")

def BuildRateLimitCooldownEmbed(WaitSeconds: float, Category: str = "Standard", FooterLabel: str = "zibell-bots │ Rate Limiter") -> Hikari.Embed:
    EmbedMessage: Hikari.Embed = Hikari.Embed(title = "Rate Limit Reached", description = f"Please wait **{WaitSeconds:.1f}s** before executing another {Category.lower()} command.", color = Hikari.Color.from_int(COLOR_RATE_LIMIT_EMBED))
    EmbedMessage.set_footer(text = FooterLabel)
    return EmbedMessage

def RateLimit(Category: str = "Standard") -> Typing.Callable:
    async def PredicateHook(Context: Arc.GatewayContext) -> Arc.HookResult:
        if AuthorizationDecorators.IsMacroMasterOrAdmin(Context):
            return Arc.HookResult()

        try:
            RateLimitServiceInstance: RateLimit.RateLimitService = Context.get_type_dependency(RateLimit.RateLimitService)

        except Exception:
            return Arc.HookResult()

        IsAllowed, RemainingWait = RateLimitServiceInstance.CheckRateLimit(int(Context.author.id), Category = Category)
        if not IsAllowed:
            CooldownEmbed: Hikari.Embed = BuildRateLimitCooldownEmbed(RemainingWait, Category)
            await Context.respond(embed = CooldownEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
            return Arc.HookResult(abort = True)

        return Arc.HookResult()

    return Arc.with_hook(PredicateHook)
