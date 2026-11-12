import typing                               as Typing
import pydantic                             as Pydantic
import Common.Services.DebugService         as Debug
import Boffn.Services.DraconicScriptService as DraconicScript
import Boffn.Services.DND5EPlatformClient   as PlatformClient

class SnippetEntry(Pydantic.BaseModel):
    ID              : Typing.Optional[str] = None
    Name            : str
    Content         : str
    CreatorDiscordID: str
    ServerID        : Typing.Optional[str] = None
    CollaboratorIDs : list[str]            = Pydantic.Field(default_factory = list)
    CreatedAt       : Typing.Optional[str] = None
    UpdatedAt       : Typing.Optional[str] = None

class AliasingService:
    def __init__(self, DraconicService: Typing.Optional[DraconicScript.DraconicScriptService] = None, PlatformClientInstance: Typing.Optional[PlatformClient.DND5EPlatformClient] = None) -> None:
        self.UserSnippets        : dict[str, dict[str, SnippetEntry]]                  = dict()
        self.ServerSnippets      : dict[str, dict[str, SnippetEntry]]                  = dict()
        self.CollaboratorSnippets: dict[str, dict[str, SnippetEntry]]                  = dict()
        self.PlatformClient      : Typing.Optional[PlatformClient.DND5EPlatformClient] = PlatformClientInstance
        self.DraconicService     : DraconicScript.DraconicScriptService                = DraconicService if (DraconicService is not None) else DraconicScript.DraconicScriptService(PlatformClientInstance = self.PlatformClient)

    def IndexCollaboratorSnippet(self, Entry: SnippetEntry) -> None:
        for CollaboratorID in Entry.CollaboratorIDs:
            if (CollaboratorID not in self.CollaboratorSnippets):
                self.CollaboratorSnippets[CollaboratorID] = dict()

            self.CollaboratorSnippets[CollaboratorID][Entry.Name] = Entry

    def DeindexCollaboratorSnippet(self, Entry: SnippetEntry) -> None:
        for CollaboratorID in Entry.CollaboratorIDs:
            if (CollaboratorID in self.CollaboratorSnippets) and (Entry.Name in self.CollaboratorSnippets[CollaboratorID]):
                del self.CollaboratorSnippets[CollaboratorID][Entry.Name]

    def SetUserSnippet(self, UserID: str | int, Name: str, Content: str) -> SnippetEntry:
        UserKey  : str          = str(UserID)
        CleanName: str          = Name.strip().lower()
        NewEntry : SnippetEntry = SnippetEntry(Name = CleanName, Content = Content.strip(), CreatorDiscordID = UserKey)
        if (UserKey not in self.UserSnippets):
            self.UserSnippets[UserKey] = dict()

        self.UserSnippets[UserKey][CleanName] = NewEntry
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"User Snippet Created: UserID={UserKey}, Name=\"{CleanName}\"")
        return NewEntry

    def SetServerSnippet(self, ServerID: str | int, CreatorDiscordID: str | int, Name: str, Content: str) -> SnippetEntry:
        ServerKey : str          = str(ServerID)
        CreatorKey: str          = str(CreatorDiscordID)
        CleanName : str          = Name.strip().lower()
        NewEntry  : SnippetEntry = SnippetEntry(Name = CleanName, Content = Content.strip(), CreatorDiscordID = CreatorKey, ServerID = ServerKey)
        if (ServerKey not in self.ServerSnippets):
            self.ServerSnippets[ServerKey] = dict()

        self.ServerSnippets[ServerKey][CleanName] = NewEntry
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Server Snippet Created: ServerID={ServerKey}, Name=\"{CleanName}\"")
        return NewEntry

    def GetSnippet(self, Name: str, UserID: str | int, ServerID: Typing.Optional[str | int] = None) -> Typing.Optional[SnippetEntry]:
        CleanName: str = Name.strip().lower()
        UserKey  : str = str(UserID)

        if (UserKey in self.UserSnippets) and (CleanName in self.UserSnippets[UserKey]):
            return self.UserSnippets[UserKey][CleanName]

        if (UserKey in self.CollaboratorSnippets) and (CleanName in self.CollaboratorSnippets[UserKey]):
            return self.CollaboratorSnippets[UserKey][CleanName]

        for SnippetMap in self.UserSnippets.values():
            if (CleanName in SnippetMap):
                CandidateEntry: SnippetEntry = SnippetMap[CleanName]
                if (UserKey in CandidateEntry.CollaboratorIDs):
                    self.IndexCollaboratorSnippet(CandidateEntry)
                    return CandidateEntry

        if (ServerID is not None):
            ServerKey: str = str(ServerID)
            if (ServerKey in self.ServerSnippets) and (CleanName in self.ServerSnippets[ServerKey]):
                return self.ServerSnippets[ServerKey][CleanName]

        return None

    def DeleteUserSnippet(self, UserID: str | int, Name: str) -> bool:
        UserKey  : str = str(UserID)
        CleanName: str = Name.strip().lower()
        if (UserKey in self.UserSnippets) and (CleanName in self.UserSnippets[UserKey]):
            DeletedEntry: SnippetEntry = self.UserSnippets[UserKey].pop(CleanName)
            self.DeindexCollaboratorSnippet(DeletedEntry)
            Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"User Snippet Deleted: UserID={UserKey}, Name=\"{CleanName}\"")
            return True

        return False

    def DeleteServerSnippet(self, ServerID: str | int, Name: str) -> bool:
        ServerKey: str = str(ServerID)
        CleanName: str = Name.strip().lower()
        if (ServerKey in self.ServerSnippets) and (CleanName in self.ServerSnippets[ServerKey]):
            DeletedEntry: SnippetEntry = self.ServerSnippets[ServerKey].pop(CleanName)
            self.DeindexCollaboratorSnippet(DeletedEntry)
            Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Server Snippet Deleted: ServerID={ServerKey}, Name=\"{CleanName}\"")
            return True

        return False

    def ListUserSnippets(self, UserID: str | int) -> list[SnippetEntry]:
        UserKey         : str                     = str(UserID)
        OwnedList       : list[SnippetEntry]      = list(self.UserSnippets.get(UserKey, dict()).values())
        SharedDictionary: dict[str, SnippetEntry] = dict(self.CollaboratorSnippets.get(UserKey, dict()))

        for OtherUserID, SnippetMap in self.UserSnippets.items():
            if (OtherUserID != UserKey):
                for Entry in SnippetMap.values():
                    if (UserKey in Entry.CollaboratorIDs) and (Entry.Name not in SharedDictionary):
                        SharedDictionary[Entry.Name] = Entry
                        self.IndexCollaboratorSnippet(Entry)

        return OwnedList + list(SharedDictionary.values())

    def ListServerSnippets(self, ServerID: str | int) -> list[SnippetEntry]:
        return list(self.ServerSnippets.get(str(ServerID), dict()).values())

    async def LoadUserSnippets(self, UserID: str | int) -> list[SnippetEntry]:
        UserKey: str = str(UserID)
        if (self.PlatformClient is not None):
            try:
                Records: list[dict[str, Typing.Any]] = await self.PlatformClient.FetchSnippets(Scope = "User", OwnerID = UserKey)
                if (UserKey not in self.UserSnippets):
                    self.UserSnippets[UserKey] = dict()

                for Record in Records:
                    LoadedEntry: SnippetEntry = SnippetEntry(ID = Record.get("ID"), Name = Record.get("Name", ""), Content = Record.get("Content", ""), CreatorDiscordID = Record.get("OwnerID", UserKey), ServerID = Record.get("ServerID"), CollaboratorIDs = Record.get("CollaboratorIDs", []), CreatedAt = Record.get("CreatedAt"), UpdatedAt = Record.get("UpdatedAt"))
                    self.UserSnippets[UserKey][LoadedEntry.Name] = LoadedEntry
                    self.IndexCollaboratorSnippet(LoadedEntry)

            except Exception as LoadError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to load user snippets from Platform: {str(LoadError)}")

        return self.ListUserSnippets(UserKey)

    async def LoadServerSnippets(self, ServerID: str | int) -> list[SnippetEntry]:
        ServerKey: str = str(ServerID)
        if (self.PlatformClient is not None):
            try:
                Records: list[dict[str, Typing.Any]] = await self.PlatformClient.FetchSnippets(Scope = "Server", ServerID = ServerKey)
                if (ServerKey not in self.ServerSnippets):
                    self.ServerSnippets[ServerKey] = dict()

                for Record in Records:
                    LoadedEntry: SnippetEntry = SnippetEntry(ID = Record.get("ID"), Name = Record.get("Name", ""), Content = Record.get("Content", ""), CreatorDiscordID = Record.get("OwnerID", ""), ServerID = Record.get("ServerID", ServerKey), CollaboratorIDs = Record.get("CollaboratorIDs", []), CreatedAt = Record.get("CreatedAt"), UpdatedAt = Record.get("UpdatedAt"))
                    self.ServerSnippets[ServerKey][LoadedEntry.Name] = LoadedEntry
                    self.IndexCollaboratorSnippet(LoadedEntry)

            except Exception as LoadError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to load server snippets from Platform: {str(LoadError)}")

        return self.ListServerSnippets(ServerKey)

    async def SetUserSnippetAsync(self, UserID: str | int, Name: str, Content: str) -> SnippetEntry:
        UserKey      : str                           = str(UserID)
        CleanName    : str                           = Name.strip().lower()
        ExistingEntry: Typing.Optional[SnippetEntry] = self.UserSnippets.get(UserKey, dict()).get(CleanName)
        RecordID     : Typing.Optional[str]          = ExistingEntry.ID if (ExistingEntry is not None) else None
        Collaborators: list[str]                     = ExistingEntry.CollaboratorIDs if (ExistingEntry is not None) else []

        if (self.PlatformClient is not None):
            try:
                CreatedRecord = await self.PlatformClient.CreateSnippet({
                    "Name"           : CleanName,
                    "Content"        : Content.strip(),
                    "Scope"          : "User",
                    "OwnerID"        : UserKey,
                    "CollaboratorIDs": Collaborators
                })
                if isinstance(CreatedRecord, dict):
                    RecordID = CreatedRecord.get("ID", RecordID)

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to sync user snippet to platform: {str(SyncError)}")

        NewEntry: SnippetEntry = SnippetEntry(ID = RecordID, Name = CleanName, Content = Content.strip(), CreatorDiscordID = UserKey, CollaboratorIDs = Collaborators)
        if (UserKey not in self.UserSnippets):
            self.UserSnippets[UserKey] = dict()

        self.UserSnippets[UserKey][CleanName] = NewEntry
        self.IndexCollaboratorSnippet(NewEntry)
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"User Snippet Saved: UserID={UserKey}, Name=\"{CleanName}\"")
        return NewEntry

    async def SetServerSnippetAsync(self, ServerID: str | int, CreatorDiscordID: str | int, Name: str, Content: str) -> SnippetEntry:
        ServerKey    : str                           = str(ServerID)
        CreatorKey   : str                           = str(CreatorDiscordID)
        CleanName    : str                           = Name.strip().lower()
        ExistingEntry: Typing.Optional[SnippetEntry] = self.ServerSnippets.get(ServerKey, dict()).get(CleanName)
        RecordID     : Typing.Optional[str]          = ExistingEntry.ID if (ExistingEntry is not None) else None
        Collaborators: list[str]                     = ExistingEntry.CollaboratorIDs if (ExistingEntry is not None) else []

        if (self.PlatformClient is not None):
            try:
                CreatedRecord = await self.PlatformClient.CreateSnippet({
                    "Name"           : CleanName,
                    "Content"        : Content.strip(),
                    "Scope"          : "Server",
                    "OwnerID"        : CreatorKey,
                    "ServerID"       : ServerKey,
                    "CollaboratorIDs": Collaborators
                })
                if isinstance(CreatedRecord, dict):
                    RecordID = CreatedRecord.get("ID", RecordID)

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to sync server snippet to platform: {str(SyncError)}")

        NewEntry: SnippetEntry = SnippetEntry(ID = RecordID, Name = CleanName, Content = Content.strip(), CreatorDiscordID = CreatorKey, ServerID = ServerKey, CollaboratorIDs = Collaborators)
        if (ServerKey not in self.ServerSnippets):
            self.ServerSnippets[ServerKey] = dict()

        self.ServerSnippets[ServerKey][CleanName] = NewEntry
        self.IndexCollaboratorSnippet(NewEntry)
        Debug.LogMessage(Level = Debug.LogLevel.Info, Message = f"Server Snippet Saved: ServerID={ServerKey}, Name=\"{CleanName}\"")
        return NewEntry

    def CanEditSnippet(self, Snippet: SnippetEntry, RequestingUserID: str | int, IsAdminOrMacroMaster: bool = False) -> bool:
        if IsAdminOrMacroMaster:
            return True

        UserStr: str = str(RequestingUserID)
        return ((Snippet.CreatorDiscordID == UserStr) or (UserStr in Snippet.CollaboratorIDs))

    def CanShareSnippet(self, Snippet: SnippetEntry, RequestingUserID: str | int, IsAdminOrMacroMaster: bool = False) -> bool:
        if IsAdminOrMacroMaster:
            return True

        return (Snippet.CreatorDiscordID == str(RequestingUserID))

    async def EditSnippetAsync(self, Name: str, Content: str, UserID: str | int, ServerID: Typing.Optional[str | int] = None, IsAdminOrMacroMaster: bool = False) -> Typing.Optional[SnippetEntry]:
        CleanName: str                           = Name.strip().lower()
        Target   : Typing.Optional[SnippetEntry] = self.GetSnippet(CleanName, UserID, ServerID)
        if (Target is None):
            for UserMap in self.UserSnippets.values():
                if (CleanName in UserMap):
                    Target = UserMap[CleanName]
                    break

            if (Target is None):
                for ServerMap in self.ServerSnippets.values():
                    if (CleanName in ServerMap):
                        Target = ServerMap[CleanName]
                        break

        if (Target is None):
            return None

        if not self.CanEditSnippet(Target, UserID, IsAdminOrMacroMaster):
            raise PermissionError(f"User {UserID} is not authorized to edit snippet '{CleanName}'")

        Target.Content = Content.strip()
        if (Target.ID is not None) and (self.PlatformClient is not None):
            try:
                await self.PlatformClient.UpdateSnippet(Target.ID, {"Content": Target.Content})

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to sync edit snippet on platform: {str(SyncError)}")

        return Target

    async def ShareSnippetAsync(self, Name: str, TargetUserID: str | int, RequestingUserID: str | int, ServerID: Typing.Optional[str | int] = None, IsAdminOrMacroMaster: bool = False) -> Typing.Optional[SnippetEntry]:
        CleanName: str                           = Name.strip().lower()
        Target   : Typing.Optional[SnippetEntry] = self.GetSnippet(CleanName, RequestingUserID, ServerID)
        if (Target is None) and IsAdminOrMacroMaster:
            for UserMap in self.UserSnippets.values():
                if (CleanName in UserMap):
                    Target = UserMap[CleanName]
                    break

            if (Target is None):
                for ServerMap in self.ServerSnippets.values():
                    if (CleanName in ServerMap):
                        Target = ServerMap[CleanName]
                        break

        if (Target is None):
            return None

        if not self.CanShareSnippet(Target, RequestingUserID, IsAdminOrMacroMaster):
            raise PermissionError(f"User {RequestingUserID} is not authorized to share snippet '{CleanName}'")

        TargetUserStr: str = str(TargetUserID)
        if (TargetUserStr not in Target.CollaboratorIDs):
            Target.CollaboratorIDs.append(TargetUserStr)
            self.IndexCollaboratorSnippet(Target)

        if (Target.ID is not None) and (self.PlatformClient is not None):
            try:
                await self.PlatformClient.UpdateSnippet(Target.ID, {"CollaboratorIDs": Target.CollaboratorIDs})

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to sync share snippet on platform: {str(SyncError)}")

        return Target

    async def DeleteUserSnippetAsync(self, UserID: str | int, Name: str, RequestingUserID: str | int, IsAdminOrMacroMaster: bool = False) -> bool:
        CleanName: str                           = Name.strip().lower()
        UserKey  : str                           = str(UserID)
        Target   : Typing.Optional[SnippetEntry] = self.UserSnippets.get(UserKey, dict()).get(CleanName)
        if (Target is None):
            return False

        if not self.CanShareSnippet(Target, RequestingUserID, IsAdminOrMacroMaster):
            raise PermissionError(f"User {RequestingUserID} is not authorized to delete snippet '{CleanName}'")

        if (Target.ID is not None) and (self.PlatformClient is not None):
            try:
                await self.PlatformClient.DeleteSnippet(Target.ID)

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to delete snippet on platform: {str(SyncError)}")

        self.DeindexCollaboratorSnippet(Target)
        del self.UserSnippets[UserKey][CleanName]
        return True

    async def DeleteServerSnippetAsync(self, ServerID: str | int, Name: str, RequestingUserID: str | int, IsAdminOrMacroMaster: bool = False) -> bool:
        CleanName: str                           = Name.strip().lower()
        ServerKey: str                           = str(ServerID)
        Target   : Typing.Optional[SnippetEntry] = self.ServerSnippets.get(ServerKey, dict()).get(CleanName)
        if (Target is None):
            return False

        if not (IsAdminOrMacroMaster or (Target.CreatorDiscordID == str(RequestingUserID))):
            raise PermissionError(f"User {RequestingUserID} is not authorized to delete server snippet '{CleanName}'")

        if (Target.ID is not None) and (self.PlatformClient is not None):
            try:
                await self.PlatformClient.DeleteSnippet(Target.ID)

            except Exception as SyncError:
                Debug.LogMessage(Level = Debug.LogLevel.Warning, Message = f"Failed to delete server snippet on platform: {str(SyncError)}")

        self.DeindexCollaboratorSnippet(Target)
        del self.ServerSnippets[ServerKey][CleanName]
        return True

    def ExpandSnippets(self, InputText: str, UserID: str | int, ServerID: Typing.Optional[str | int] = None) -> str:
        AvailableSnippets: dict[str, str] = dict()

        if (ServerID is not None):
            ServerKey: str = str(ServerID)
            for Snippet in self.ServerSnippets.get(ServerKey, dict()).values():
                AvailableSnippets[Snippet.Name.lower()] = Snippet.Content

        UserKey: str = str(UserID)
        for Snippet in self.CollaboratorSnippets.get(UserKey, dict()).values():
            AvailableSnippets[Snippet.Name.lower()] = Snippet.Content

        for OtherUserID, SnippetMap in self.UserSnippets.items():
            if (OtherUserID != UserKey):
                for Snippet in SnippetMap.values():
                    if (UserKey in Snippet.CollaboratorIDs) and (Snippet.Name.lower() not in AvailableSnippets):
                        AvailableSnippets[Snippet.Name.lower()] = Snippet.Content
                        self.IndexCollaboratorSnippet(Snippet)

        for Snippet in self.UserSnippets.get(UserKey, dict()).values():
            AvailableSnippets[Snippet.Name.lower()] = Snippet.Content

        if not AvailableSnippets:
            return InputText

        Tokens        : list[str] = InputText.split(" ")
        ExpandedTokens: list[str] = [AvailableSnippets.get(Token.lower(), Token) for Token in Tokens]
        return " ".join(ExpandedTokens)
