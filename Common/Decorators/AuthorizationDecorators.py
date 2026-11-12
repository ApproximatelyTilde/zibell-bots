import typing                                  as Typing
import arc                                     as Arc
import hikari                                  as Hikari
import Common.Services.ServerSettingsService   as ServerSettings

DUNGEON_MASTER_ROLE_NAMES: frozenset[str] = frozenset({"dm", "game master", "dungeon master", "gm", "referee", "macro master"})

def ResolveMemberRoles(Member: Typing.Optional[Hikari.InteractionMember], GuildID: Typing.Optional[Hikari.Snowflake], Cache: Typing.Any) -> list[Typing.Any]:
    if (Member is None):
        return []

    CachedRoles: list[Typing.Any] = []
    if (Cache is not None) and (GuildID is not None):
        GuildRolesView: Typing.Any = Cache.get_roles_view_for_guild(GuildID)
        for RoleID in Member.role_ids:
            FoundRole: Typing.Any = GuildRolesView.get(RoleID)
            if (FoundRole is not None):
                CachedRoles.append(FoundRole)

    return CachedRoles

def IsMemberMacroMasterOrAdmin(Member: Typing.Optional[Hikari.InteractionMember], Guild: Typing.Optional[Hikari.GatewayGuild], GuildID: Typing.Optional[Hikari.Snowflake], Cache: Typing.Any, SettingsService: Typing.Optional[ServerSettings.ServerSettingsService] = None) -> bool:
    if (GuildID is None):
        return True

    if (Member is None):
        return False

    if (Guild is not None) and (Member.id == Guild.owner_id):
        return True

    PermissionsValue: Hikari.Permissions = Member.permissions
    if (PermissionsValue & (Hikari.Permissions.ADMINISTRATOR | Hikari.Permissions.MANAGE_GUILD)):
        return True

    TargetRoleName: str                  = ServerSettings.DEFAULT_MACRO_MASTER_ROLE_NAME.lower()
    TargetRoleID  : Typing.Optional[str] = None
    if (SettingsService is not None):
        CachedSettings: Typing.Optional[ServerSettings.ServerSettingsModel] = SettingsService.SettingsCache.get(str(GuildID))
        if (CachedSettings is not None):
            TargetRoleName = CachedSettings.MacroMasterRoleName.lower()
            TargetRoleID   = CachedSettings.MacroMasterRoleID

    if (TargetRoleID is not None) and (any(str(RoleID) == TargetRoleID for RoleID in Member.role_ids)):
        return True

    for AssignedRole in ResolveMemberRoles(Member, GuildID, Cache):
        if (str(getattr(AssignedRole, "name", "")).lower() == TargetRoleName):
            return True

    return False

def IsMemberDungeonMasterOrMacroMaster(Member: Typing.Optional[Hikari.InteractionMember], Guild: Typing.Optional[Hikari.GatewayGuild], GuildID: Typing.Optional[Hikari.Snowflake], Cache: Typing.Any, SettingsService: Typing.Optional[ServerSettings.ServerSettingsService] = None) -> bool:
    if (GuildID is None):
        return True

    if IsMemberMacroMasterOrAdmin(Member, Guild, GuildID, Cache, SettingsService = SettingsService):
        return True

    if (Member is None):
        return False

    PermissionsValue: Hikari.Permissions = Member.permissions
    if (PermissionsValue & (Hikari.Permissions.ADMINISTRATOR | Hikari.Permissions.MANAGE_CHANNELS)):
        return True

    for AssignedRole in ResolveMemberRoles(Member, GuildID, Cache):
        if (str(getattr(AssignedRole, "name", "")).lower() in DUNGEON_MASTER_ROLE_NAMES):
            return True

    return False

def IsMacroMasterOrAdmin(Context: Arc.GatewayContext, SettingsService: Typing.Optional[ServerSettings.ServerSettingsService] = None) -> bool:
    ResolvedSettings: Typing.Optional[ServerSettings.ServerSettingsService] = SettingsService
    if (ResolvedSettings is None):
        try:
            ResolvedSettings = Context.get_type_dependency(ServerSettings.ServerSettingsService)

        except Exception:
            ResolvedSettings = None

    Cache: Typing.Any = getattr(Context.client.app, "cache", None)
    return IsMemberMacroMasterOrAdmin(Context.member, Context.get_guild(), Context.guild_id, Cache, SettingsService = ResolvedSettings)

def IsDungeonMasterOrMacroMaster(Context: Arc.GatewayContext, SettingsService: Typing.Optional[ServerSettings.ServerSettingsService] = None) -> bool:
    ResolvedSettings: Typing.Optional[ServerSettings.ServerSettingsService] = SettingsService
    if (ResolvedSettings is None):
        try:
            ResolvedSettings = Context.get_type_dependency(ServerSettings.ServerSettingsService)

        except Exception:
            ResolvedSettings = None

    Cache: Typing.Any = getattr(Context.client.app, "cache", None)
    return IsMemberDungeonMasterOrMacroMaster(Context.member, Context.get_guild(), Context.guild_id, Cache, SettingsService = ResolvedSettings)

async def MacroMasterOrAdminHook(Context: Arc.GatewayContext) -> Arc.HookResult:
    if not IsMacroMasterOrAdmin(Context):
        await Context.respond("You need Administrator, Manage Server, or the Macro Master role to use this command.", flags = Hikari.MessageFlag.EPHEMERAL)
        return Arc.HookResult(abort = True)

    return Arc.HookResult()

async def DungeonMasterOrMacroMasterHook(Context: Arc.GatewayContext) -> Arc.HookResult:
    if not IsDungeonMasterOrMacroMaster(Context):
        await Context.respond("You need DM/GM, Manage Channels, Administrator, or the Macro Master role to use this command.", flags = Hikari.MessageFlag.EPHEMERAL)
        return Arc.HookResult(abort = True)

    return Arc.HookResult()

def RequireMacroMasterOrAdmin() -> Typing.Callable:
    return Arc.with_hook(MacroMasterOrAdminHook)

def RequireDungeonMasterOrMacroMaster() -> Typing.Callable:
    return Arc.with_hook(DungeonMasterOrMacroMasterHook)
