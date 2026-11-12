import Common.Application.BotFactory            as BotFactory
import Common.Services.DebugService             as Debug
import Common.Services.TargetResolverService    as TargetResolver
import Boffn.Configuration.Config               as Config
import Boffn.Services.DND5EPlatformClient       as DND5EPlatform
import Boffn.Services.CharacterStateService     as CharacterState
import Boffn.Services.AliasingService           as Aliasing

BOFFN_EXTENSIONS: list[str] = [
    "Boffn.Application.Commands.DiceCommands",
    "Boffn.Application.Commands.CheckCommands",
    "Boffn.Application.Commands.TrackingCommands",
    "Boffn.Application.Commands.ActionCommands",
    "Boffn.Application.Commands.CharacterCommands",
    "Boffn.Application.Commands.InitiativeCommands",
    "Boffn.Application.Commands.AliasingCommands",
    "Boffn.Application.Commands.LookupCommands"
]

def BuildBoffnRuntime() -> BotFactory.BotRuntime:
    Settings        : Config.BoffnSettings                 = Config.LoadSettings()
    PlatformInstance: DND5EPlatform.DND5EPlatformClient    = DND5EPlatform.DND5EPlatformClient(BaseURL = Settings.PLATFORM_API_URL, SecretKey = Settings.SECRET_KEY)
    StateService    : CharacterState.CharacterStateService = CharacterState.CharacterStateService(PlatformClientInstance = PlatformInstance)
    AliasingInstance: Aliasing.AliasingService             = Aliasing.AliasingService(PlatformClientInstance = PlatformInstance)
    ResolverService : TargetResolver.TargetResolverService = TargetResolver.TargetResolverService(StateService = StateService, GameSystem = "DND5E", SystemDisplayName = "Dungeons & Dragons")
    ExtraDeps       : dict[type, object]                   = {
        DND5EPlatform.DND5EPlatformClient   : PlatformInstance,
        CharacterState.CharacterStateService: StateService,
        Aliasing.AliasingService            : AliasingInstance,
        TargetResolver.TargetResolverService: ResolverService
    }
    return BotFactory.BuildBotRuntime(Identity = Config.BOFFN_IDENTITY, Settings = Settings, Platform = PlatformInstance, Extensions = BOFFN_EXTENSIONS, ExtraDependencies = ExtraDeps)

def StartApplication() -> None:
    RuntimeObject: BotFactory.BotRuntime = BuildBoffnRuntime()
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Starting Boffn: Environment={RuntimeObject.Settings.ENVIRONMENT}")
    RuntimeObject.Bot.run()

if (__name__ == "__main__"):
    StartApplication()
