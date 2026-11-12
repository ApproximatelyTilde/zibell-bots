import Common.Application.BotFactory            as BotFactory
import Common.Services.DebugService             as Debug
import Common.Services.TargetResolverService    as TargetResolver
import Beepr.Configuration.Config               as Config
import Beepr.Services.MGT2EPlatformClient       as MGT2EPlatform
import Beepr.Services.MGT2EStateService         as MGT2EState

BEEPR_EXTENSIONS: list[str] = [
    "Beepr.Application.Commands.DiceCommands",
    "Beepr.Application.Commands.CheckCommands",
    "Beepr.Application.Commands.CharacterCommands",
    "Beepr.Application.Commands.CombatCommands",
    "Beepr.Application.Commands.LookupCommands"
]

def BuildBeeprRuntime() -> BotFactory.BotRuntime:
    Settings        : Config.BeeprSettings               = Config.LoadSettings()
    PlatformInstance: MGT2EPlatform.MGT2EPlatformClient  = MGT2EPlatform.MGT2EPlatformClient(BaseURL = Settings.PLATFORM_API_URL, SecretKey = Settings.SECRET_KEY)
    StateService    : MGT2EState.MGT2EStateService       = MGT2EState.MGT2EStateService(PlatformClientInstance = PlatformInstance)
    ResolverService : TargetResolver.TargetResolverService = TargetResolver.TargetResolverService(StateService = StateService, GameSystem = "MGT2E", SystemDisplayName = "Mongoose Traveller")
    ExtraDeps       : dict[type, object]                 = {
        MGT2EPlatform.MGT2EPlatformClient   : PlatformInstance,
        MGT2EState.MGT2EStateService        : StateService,
        TargetResolver.TargetResolverService: ResolverService
    }
    return BotFactory.BuildBotRuntime(Identity = Config.BEEPR_IDENTITY, Settings = Settings, Platform = PlatformInstance, Extensions = BEEPR_EXTENSIONS, ExtraDependencies = ExtraDeps)

def StartApplication() -> None:
    RuntimeObject: BotFactory.BotRuntime = BuildBeeprRuntime()
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Starting Beepr: Environment={RuntimeObject.Settings.ENVIRONMENT}")
    RuntimeObject.Bot.run()

if (__name__ == "__main__"):
    StartApplication()
