import typing                                   as Typing
import arc                                      as Arc
import hikari                                   as Hikari
import Common.Configuration.BaseConfig          as BaseConfig
import Common.Services.DebugService             as Debug
import Common.Services.ServerSettingsService    as ServerSettings
import Common.Decorators.AuthorizationDecorators as AuthorizationDecorators

COLOR_SUCCESS_EMBED: int = 0x005E00

Plugin        : Arc.GatewayPlugin = Arc.GatewayPlugin("SystemCommands")
SettingsGroup : Arc.SlashGroup    = Plugin.include_slash_group("settings", "Configure bot settings.")
ServerSubGroup: Arc.SlashSubGroup = SettingsGroup.include_subgroup("server", "Configure per-server settings.")

@Plugin.include
@Arc.slash_command("ping", "Check gateway latency.")
async def PingCommand(Context: Arc.GatewayContext, Identity: BaseConfig.BotIdentity = Arc.inject()) -> None:
    RawLatency         : float = getattr(Context.client.app, "heartbeat_latency", 0.0)
    LatencyMilliseconds: int   = round(RawLatency * 1000) if (RawLatency == RawLatency) else 0
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"System Ping Executed: Bot=\"{Identity.Name}\", Latency={LatencyMilliseconds}ms, UserID={Context.author.id}")
    ResponseEmbed: Hikari.Embed = Hikari.Embed(title = "Pong!", description = f"Gateway Latency: {LatencyMilliseconds} ms", color = Hikari.Color.from_int(Identity.AccentColor))
    ResponseEmbed.set_footer(text = f"{Identity.Name} │ System Diagnostics")
    await Context.respond(embed = ResponseEmbed)

@Plugin.include
@Arc.slash_command("status", "Check operational status.")
async def StatusCommand(Context: Arc.GatewayContext, Identity: BaseConfig.BotIdentity = Arc.inject(), BaseSettings: BaseConfig.BaseBotSettings = Arc.inject(), SettingsService: ServerSettings.ServerSettingsService = Arc.inject()) -> None:
    RawLatency         : float                              = getattr(Context.client.app, "heartbeat_latency", 0.0)
    LatencyMilliseconds: int                                = round(RawLatency * 1000) if (RawLatency == RawLatency) else 0
    GuildSettings      : ServerSettings.ServerSettingsModel = await SettingsService.GetServerSettings(Context.guild_id)
    Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"System Status Executed: Bot=\"{Identity.Name}\", UserID={Context.author.id}")
    ResponseEmbed: Hikari.Embed = Hikari.Embed(title = f"{Identity.Name} — Status", description = "Operational — Gateway Connected", color = Hikari.Color.from_int(Identity.AccentColor))
    ResponseEmbed.add_field(name = "Environment", value = BaseSettings.ENVIRONMENT, inline = True)
    ResponseEmbed.add_field(name = "Game System", value = Identity.GameSystem, inline = True)
    ResponseEmbed.add_field(name = "Gateway Latency", value = f"{LatencyMilliseconds} ms", inline = True)
    ResponseEmbed.add_field(name = "Macro Master Role", value = f"`{GuildSettings.MacroMasterRoleName}`", inline = True)
    ResponseEmbed.add_field(name = "Platform URL", value = BaseSettings.PLATFORM_API_URL, inline = False)
    ResponseEmbed.set_footer(text = f"{Identity.Name} │ System Diagnostics")
    await Context.respond(embed = ResponseEmbed)

@ServerSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("view", "View current server settings.")
async def ViewServerSettings(Context: Arc.GatewayContext, Identity: BaseConfig.BotIdentity = Arc.inject(), SettingsService: ServerSettings.ServerSettingsService = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server settings can only be viewed inside a server.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    SettingsRecord: ServerSettings.ServerSettingsModel = await SettingsService.GetServerSettings(Context.guild_id)
    GuildObject   : Typing.Optional[Hikari.GatewayGuild] = Context.get_guild()
    GuildName     : str                                = GuildObject.name if (GuildObject is not None) else str(Context.guild_id)
    RoleDisplay   : str                                = f"<@&{SettingsRecord.MacroMasterRoleID}>" if (SettingsRecord.MacroMasterRoleID is not None) else f"Default role named `{SettingsRecord.MacroMasterRoleName}`"
    ResponseEmbed : Hikari.Embed                       = Hikari.Embed(title = f"Server Settings: {GuildName}", color = Hikari.Color.from_int(Identity.AccentColor))
    ResponseEmbed.add_field(name = "Macro Master Role", value = RoleDisplay, inline = False)
    ResponseEmbed.set_footer(text = f"{Identity.Name} │ Server Settings")
    await Context.respond(embed = ResponseEmbed)

@ServerSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("role", "Set the Macro Master role for this server.")
async def SetMacroMasterRole(Context: Arc.GatewayContext, Role: Arc.Option[Hikari.Role, Arc.RoleParams("Role granted Macro Master privileges.", name = "role")], Identity: BaseConfig.BotIdentity = Arc.inject(), SettingsService: ServerSettings.ServerSettingsService = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server settings can only be configured inside a server.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    UpdatedSettings: ServerSettings.ServerSettingsModel = await SettingsService.UpdateServerSettings(Context.guild_id, MacroMasterRoleID = str(Role.id), MacroMasterRoleName = Role.name)
    ResponseEmbed  : Hikari.Embed                       = Hikari.Embed(title = "Macro Master Role Updated", description = f"The Macro Master role for this server is now **`{UpdatedSettings.MacroMasterRoleName}`** (`{UpdatedSettings.MacroMasterRoleID}`).", color = Hikari.Color.from_int(COLOR_SUCCESS_EMBED))
    ResponseEmbed.set_footer(text = f"{Identity.Name} │ Server Settings")
    await Context.respond(embed = ResponseEmbed)

@ServerSubGroup.include
@AuthorizationDecorators.RequireMacroMasterOrAdmin()
@Arc.slash_subcommand("reset", "Reset server settings to defaults.")
async def ResetServerSettings(Context: Arc.GatewayContext, Identity: BaseConfig.BotIdentity = Arc.inject(), SettingsService: ServerSettings.ServerSettingsService = Arc.inject()) -> None:
    if (Context.guild_id is None):
        await Context.respond("Server settings can only be reset inside a server.", flags = Hikari.MessageFlag.EPHEMERAL)
        return

    ResetRecord  : ServerSettings.ServerSettingsModel = await SettingsService.ResetServerSettings(Context.guild_id)
    ResponseEmbed: Hikari.Embed                       = Hikari.Embed(title = "Server Settings Reset", description = f"Server settings have been reset to defaults.\n\n• Macro Master Role: **`{ResetRecord.MacroMasterRoleName}`**", color = Hikari.Color.from_int(COLOR_SUCCESS_EMBED))
    ResponseEmbed.set_footer(text = f"{Identity.Name} │ Server Settings")
    await Context.respond(embed = ResponseEmbed)

@Arc.loader
def Load(Client: Arc.GatewayClient) -> None:
    Client.add_plugin(Plugin)

@Arc.unloader
def Unload(Client: Arc.GatewayClient) -> None:
    Client.remove_plugin(Plugin)
