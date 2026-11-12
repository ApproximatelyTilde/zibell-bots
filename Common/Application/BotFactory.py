import datetime                                 as DateTime
import typing                                   as Typing
import alluka                                   as Alluka
import arc                                      as Arc
import hikari                                   as Hikari
import miru                                     as Miru
import Common.Configuration.BaseConfig          as BaseConfig
import Common.Services.DebugService             as Debug
import Common.Services.DiceService              as Dice
import Common.Services.PlatformClient           as PlatformClient
import Common.Services.ServerSettingsService    as ServerSettings
import Common.Services.EncounterManagerService  as EncounterManager
import Common.Services.RateLimitService         as RateLimit
import Common.Decorators.RateLimitDecorator     as RateLimitDecorator

class BotRuntime:
    def __init__(self, Identity: BaseConfig.BotIdentity, Settings: BaseConfig.BaseBotSettings, Bot: Hikari.GatewayBot, ArcClient: Arc.GatewayClient, MiruClient: Miru.Client, Injector: Alluka.Client, Platform: PlatformClient.BasePlatformClient, SettingsService: ServerSettings.ServerSettingsService, Encounters: EncounterManager.EncounterManagerService, Limiter: RateLimit.RateLimitService, DiceRoller: Dice.DiceRollerService) -> None:
        self.Identity       : BaseConfig.BotIdentity                 = Identity
        self.Settings       : BaseConfig.BaseBotSettings             = Settings
        self.Bot            : Hikari.GatewayBot                      = Bot
        self.ArcClient      : Arc.GatewayClient                      = ArcClient
        self.MiruClient     : Miru.Client                            = MiruClient
        self.Injector       : Alluka.Client                          = Injector
        self.Platform       : PlatformClient.BasePlatformClient      = Platform
        self.SettingsService: ServerSettings.ServerSettingsService   = SettingsService
        self.Encounters     : EncounterManager.EncounterManagerService = Encounters
        self.Limiter        : RateLimit.RateLimitService             = Limiter
        self.DiceRoller     : Dice.DiceRollerService                 = DiceRoller
        self.StartedAt      : DateTime.datetime                      = DateTime.datetime.now(DateTime.timezone.utc)

def BuildBotRuntime(Identity: BaseConfig.BotIdentity, Settings: BaseConfig.BaseBotSettings, Platform: PlatformClient.BasePlatformClient, Extensions: list[str], ExtraDependencies: Typing.Optional[dict[type[Typing.Any], Typing.Any]] = None) -> BotRuntime:
    Debug.ConfigureLogger(Identity.Name, Environment = Settings.ENVIRONMENT)
    IntentsValue: Hikari.Intents    = Hikari.Intents.GUILDS
    BotInstance : Hikari.GatewayBot = Hikari.GatewayBot(token = Settings.DISCORD_BOT_TOKEN, intents = IntentsValue)

    InjectorInstance: Alluka.Client = Alluka.Client()
    SettingsService : ServerSettings.ServerSettingsService   = ServerSettings.ServerSettingsService(PlatformClientInstance = Platform)
    Encounters      : EncounterManager.EncounterManagerService = EncounterManager.EncounterManagerService(PlatformClientInstance = Platform, DefaultGameSystem = Identity.GameSystem, AccentColor = Identity.AccentColor)
    Limiter         : RateLimit.RateLimitService             = RateLimit.RateLimitService()
    DiceRoller      : Dice.DiceRollerService                 = Dice.DiceRollerService()

    GuildIDValue: Typing.Optional[int] = Settings.ResolveGuildID()
    DefaultGuilds: Typing.Any          = (GuildIDValue,) if (GuildIDValue is not None) else Hikari.UNDEFINED

    ArcClient : Arc.GatewayClient = Arc.GatewayClient(BotInstance, default_enabled_guilds = DefaultGuilds, injector = InjectorInstance, autosync = True, autodefer = True)
    MiruClient: Miru.Client       = Miru.Client(BotInstance, injector = InjectorInstance, stop_bound_on_delete = False)

    RuntimeObject: BotRuntime = BotRuntime(Identity = Identity, Settings = Settings, Bot = BotInstance, ArcClient = ArcClient, MiruClient = MiruClient, Injector = InjectorInstance, Platform = Platform, SettingsService = SettingsService, Encounters = Encounters, Limiter = Limiter, DiceRoller = DiceRoller)

    InjectorInstance.set_type_dependency(BaseConfig.BotIdentity, Identity)
    InjectorInstance.set_type_dependency(BaseConfig.BaseBotSettings, Settings)
    InjectorInstance.set_type_dependency(PlatformClient.BasePlatformClient, Platform)
    InjectorInstance.set_type_dependency(ServerSettings.ServerSettingsService, SettingsService)
    InjectorInstance.set_type_dependency(EncounterManager.EncounterManagerService, Encounters)
    InjectorInstance.set_type_dependency(RateLimit.RateLimitService, Limiter)
    InjectorInstance.set_type_dependency(Dice.DiceRollerService, DiceRoller)
    InjectorInstance.set_type_dependency(Miru.Client, MiruClient)
    InjectorInstance.set_type_dependency(BotRuntime, RuntimeObject)

    if (ExtraDependencies is not None):
        for DepType, DepInstance in ExtraDependencies.items():
            InjectorInstance.set_type_dependency(DepType, DepInstance)

    @ArcClient.listen(Arc.StartedEvent)
    async def OnStarted(Event: Arc.StartedEvent) -> None:
        BotUser    : Typing.Optional[Hikari.OwnUser] = BotInstance.get_me()
        BotUsername: str                             = BotUser.username if (BotUser is not None) else Identity.Name
        GuildCount : int                             = len(BotInstance.cache.get_guilds_view())
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Gateway Connection Established: Bot=\"{BotUsername}\", GuildCount={GuildCount}")
        ActivityObject: Hikari.Activity = Hikari.Activity(name = Identity.Presence, type = Hikari.ActivityType.LISTENING)
        await BotInstance.update_presence(status = Hikari.Status.ONLINE, activity = ActivityObject)

    @ArcClient.listen(Arc.StoppingEvent)
    async def OnStopping(Event: Arc.StoppingEvent) -> None:
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Shutting Down {Identity.Name}")
        await Platform.Close()

    @ArcClient.listen(Arc.CommandErrorEvent)
    async def OnCommandError(Event: Arc.CommandErrorEvent) -> None:
        ErrorObject: BaseException = Event.exception
        if isinstance(ErrorObject, RateLimitDecorator.RateLimitExceeded):
            CooldownEmbed: Hikari.Embed = RateLimitDecorator.BuildRateLimitCooldownEmbed(ErrorObject.WaitSeconds, ErrorObject.Category, FooterLabel = Identity.FooterLabel)
            await Event.context.respond(embed = CooldownEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if isinstance(ErrorObject, Arc.UnderCooldownError):
            CooldownEmbed = RateLimitDecorator.BuildRateLimitCooldownEmbed(ErrorObject.retry_after, "Standard", FooterLabel = Identity.FooterLabel)
            await Event.context.respond(embed = CooldownEmbed, flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if isinstance(ErrorObject, Arc.InvokerMissingPermissionsError):
            await Event.context.respond("You do not have permission to use this command.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        if isinstance(ErrorObject, Arc.GuildOnlyError):
            await Event.context.respond("This command can only be used inside a server.", flags = Hikari.MessageFlag.EPHEMERAL)
            return

        Debug.LogMessage(Level = Debug.LogLevel.Error, Message = f"Unhandled Command Error: Type=\"{type(ErrorObject).__name__}\", Detail=\"{str(ErrorObject)}\"")
        if Event.context.is_valid:
            try:
                await Event.context.respond("An unexpected error occurred executing that command.", flags = Hikari.MessageFlag.EPHEMERAL)

            except Exception:
                pass

    ArcClient.load_extension("Common.Application.Commands.SystemCommands")
    for ExtensionPath in Extensions:
        ArcClient.load_extension(ExtensionPath)

    return RuntimeObject
