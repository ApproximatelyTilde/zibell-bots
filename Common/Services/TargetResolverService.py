import re                                        as RegularExpressions
import typing                                    as Typing
import uuid                                      as UUIDLibrary
import pydantic                                  as Pydantic
import Common.Services.EncounterManagerService   as EncounterManager

USER_MENTION_PATTERN: RegularExpressions.Pattern = RegularExpressions.compile(r"^<@!?(\d+)>$")

class CharacterStateProtocol(Typing.Protocol):
    async def ResolveActiveCharacter(self, DiscordUserID: int | str, ChannelID: int | str) -> Typing.Optional[dict[str, Typing.Any]]:
        ...

    async def ResolveEntityByID(self, CharacterID: str, ControllerDiscordID: Typing.Optional[str] = None) -> Typing.Optional[dict[str, Typing.Any]]:
        ...

class ResolvedTarget(Pydantic.BaseModel):
    model_config = Pydantic.ConfigDict(arbitrary_types_allowed = True)

    RawToken           : str
    DisplayName        : str
    Combatant          : Typing.Optional[EncounterManager.CombatantEntry] = None
    CharacterRecord    : Typing.Optional[dict[str, Typing.Any]]           = None
    MentionedUserID    : Typing.Optional[str]                             = None
    ControllerDiscordID: Typing.Optional[str]                             = None
    IsSynthetic        : bool                                             = False
    SystemMismatch     : bool                                             = False
    ErrorMessage       : Typing.Optional[str]                             = None

def DefaultBuildSyntheticCombatant(CharacterRecord: dict[str, Typing.Any], GameSystem: str, ControllerDiscordID: Typing.Optional[str] = None) -> EncounterManager.CombatantEntry:
    DetailData   : dict[str, Typing.Any] = CharacterRecord.get("DetailData", {})
    CharacterID  : str                   = str(CharacterRecord.get("ID", str(UUIDLibrary.uuid4())))
    CharacterName: str                   = str(CharacterRecord.get("Name", "Target"))
    EntityType   : str                   = str(CharacterRecord.get("EntityType", "Character"))

    if (GameSystem == "MGT2E"):
        Characteristics   : dict[str, int]                         = dict(DetailData.get("Characteristics", {}))
        MaxCharacteristics: dict[str, int]                         = dict(DetailData.get("MaxCharacteristics", Characteristics))
        ENDScore          : int                                    = int(Characteristics.get("Endurance", 7))
        MaxENDScore       : int                                    = int(MaxCharacteristics.get("Endurance", ENDScore))
        ArmorData         : Typing.Any                             = DetailData.get("Armor", {})
        ArmorProtection   : int                                    = int(ArmorData.get("Protection", 0)) if isinstance(ArmorData, dict) else int(ArmorData or 0)
        VehicleStats      : Typing.Optional[dict[str, Typing.Any]] = None
        if (EntityType == "Vehicle"):
            CurrentHull: int = int(DetailData.get("HullPoints", 20))
            MaximumHull: int = int(DetailData.get("MaxHullPoints", CurrentHull))
            ENDScore         = CurrentHull
            MaxENDScore      = MaximumHull
            VehicleStats     = dict(DetailData)

        return EncounterManager.CombatantEntry(ID = CharacterID, Name = CharacterName, Initiative = 0, CurrentHitPoints = ENDScore, MaxHitPoints = MaxENDScore, ArmorClass = 8, ArmorProtection = ArmorProtection, EntityType = EntityType, ParentCharacterID = CharacterRecord.get("ParentCharacterID"), IsMonster = False, ControllerDiscordID = ControllerDiscordID, CharacterID = CharacterID, Characteristics = Characteristics, MaxCharacteristics = MaxCharacteristics, VehicleStats = VehicleStats)

    HitPointsData    : dict[str, Typing.Any]                  = DetailData.get("HitPoints", {})
    CurrentHP        : int                                    = int(HitPointsData.get("CurrentHitPoints", DetailData.get("HullPoints", 10)))
    MaxHP            : int                                    = int(HitPointsData.get("MaxHitPoints", DetailData.get("MaxHullPoints", CurrentHP)))
    TempHP           : int                                    = int(HitPointsData.get("TemporaryHitPoints", 0))
    ArmorClassValue  : int                                    = int(DetailData.get("ArmorClass", {}).get("TotalArmorClass", DetailData.get("ArmorClass", 10)) if isinstance(DetailData.get("ArmorClass"), dict) else DetailData.get("ArmorClass", 10))
    PassivePerception: int                                    = int(DetailData.get("PassivePerception", 10))
    InitBonus        : int                                    = int(DetailData.get("InitiativeBonus", 0))
    VehicleStatsDND  : Typing.Optional[dict[str, Typing.Any]] = dict(DetailData) if (EntityType == "Vehicle") else None
    return EncounterManager.CombatantEntry(ID = CharacterID, Name = CharacterName, Initiative = 0, CurrentHitPoints = CurrentHP, MaxHitPoints = MaxHP, TemporaryHitPoints = TempHP, ArmorClass = ArmorClassValue, EntityType = EntityType, ParentCharacterID = CharacterRecord.get("ParentCharacterID"), IsMonster = False, ControllerDiscordID = ControllerDiscordID, CharacterID = CharacterID, PassivePerception = PassivePerception, InitiativeBonus = InitBonus, VehicleStats = VehicleStatsDND)

class TargetResolverService:
    def __init__(self, StateService: Typing.Any, GameSystem: str, SystemDisplayName: str) -> None:
        self.StateService     : Typing.Any = StateService
        self.GameSystem       : str        = GameSystem
        self.SystemDisplayName: str        = SystemDisplayName

    def ExtractMentionedUserID(self, RawToken: str) -> Typing.Optional[str]:
        MatchObject: Typing.Any = USER_MENTION_PATTERN.match(RawToken.strip())
        if (MatchObject is not None):
            return MatchObject.group(1)

        return None

    async def ValidateActiveCharacter(self, DiscordUserID: int | str, ChannelID: int | str) -> tuple[bool, Typing.Optional[dict[str, Typing.Any]], Typing.Optional[str]]:
        ActiveRecord: Typing.Optional[dict[str, Typing.Any]] = await self.StateService.ResolveActiveCharacter(DiscordUserID, ChannelID)
        if (ActiveRecord is None):
            return (False, None, f"You do not have an active {self.SystemDisplayName} character selected. Select one with `/character select`.")

        RecordSystem: str = str(ActiveRecord.get("GameSystem", self.GameSystem))
        if (RecordSystem != self.GameSystem):
            return (False, None, f"Your active character (`{ActiveRecord.get("Name", "Unknown")}`) is not a {self.SystemDisplayName} character. Select one with `/character select`.")

        return (True, ActiveRecord, None)

    def BuildSyntheticCombatantFromRecord(self, CharacterRecord: dict[str, Typing.Any], ControllerDiscordID: Typing.Optional[str] = None) -> EncounterManager.CombatantEntry:
        return DefaultBuildSyntheticCombatant(CharacterRecord, GameSystem = self.GameSystem, ControllerDiscordID = ControllerDiscordID)

    async def ResolveSingleTarget(self, TargetToken: str, ChannelID: int | str, Encounter: Typing.Optional[EncounterManager.CombatEncounter] = None) -> Typing.Optional[ResolvedTarget]:
        CleanToken     : str                  = TargetToken.strip()
        MentionedUserID: Typing.Optional[str] = self.ExtractMentionedUserID(CleanToken)

        if (MentionedUserID is not None):
            IsAllowed, ActiveRecord, ErrorMsg = await self.ValidateActiveCharacter(MentionedUserID, ChannelID)

            if (Encounter is not None):
                ControlledList  : list[EncounterManager.CombatantEntry]            = Encounter.FindCombatantsByController(MentionedUserID)
                MatchedCombatant: Typing.Optional[EncounterManager.CombatantEntry] = None
                if ControlledList:
                    if (ActiveRecord is not None):
                        ActiveID: str = str(ActiveRecord.get("ID", ""))
                        for Candidate in ControlledList:
                            if (Candidate.CharacterID == ActiveID) or (Candidate.ID == ActiveID):
                                MatchedCombatant = Candidate
                                break

                    if (MatchedCombatant is None):
                        MatchedCombatant = ControlledList[0]

                    return ResolvedTarget(RawToken = CleanToken, DisplayName = MatchedCombatant.Name, Combatant = MatchedCombatant, CharacterRecord = ActiveRecord, MentionedUserID = MentionedUserID, ControllerDiscordID = MentionedUserID, IsSynthetic = False, SystemMismatch = (not IsAllowed), ErrorMessage = ErrorMsg)

                if (ActiveRecord is not None):
                    ByName: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(str(ActiveRecord.get("Name", "")))
                    if (ByName is not None):
                        return ResolvedTarget(RawToken = CleanToken, DisplayName = ByName.Name, Combatant = ByName, CharacterRecord = ActiveRecord, MentionedUserID = MentionedUserID, ControllerDiscordID = ByName.ControllerDiscordID or MentionedUserID, IsSynthetic = False)

            if (not IsAllowed) or (ActiveRecord is None):
                return ResolvedTarget(RawToken = CleanToken, DisplayName = f"User {MentionedUserID}", MentionedUserID = MentionedUserID, ControllerDiscordID = MentionedUserID, IsSynthetic = True, SystemMismatch = True, ErrorMessage = ErrorMsg)

            SyntheticCombatant: EncounterManager.CombatantEntry = self.BuildSyntheticCombatantFromRecord(ActiveRecord, ControllerDiscordID = MentionedUserID)
            return ResolvedTarget(RawToken = CleanToken, DisplayName = str(ActiveRecord.get("Name", "Target")), Combatant = SyntheticCombatant, CharacterRecord = ActiveRecord, MentionedUserID = MentionedUserID, ControllerDiscordID = MentionedUserID, IsSynthetic = True)

        if (Encounter is not None):
            FoundCombatant: Typing.Optional[EncounterManager.CombatantEntry] = Encounter.FindCombatant(CleanToken)
            if (FoundCombatant is not None):
                LinkedRecord: Typing.Optional[dict[str, Typing.Any]] = None
                if (FoundCombatant.CharacterID is not None):
                    LinkedRecord = await self.StateService.ResolveEntityByID(FoundCombatant.CharacterID, FoundCombatant.ControllerDiscordID)

                return ResolvedTarget(RawToken = CleanToken, DisplayName = FoundCombatant.Name, Combatant = FoundCombatant, CharacterRecord = LinkedRecord, ControllerDiscordID = FoundCombatant.ControllerDiscordID, IsSynthetic = False)

        return None

    async def ResolveTargets(self, TargetTokens: list[str], ChannelID: int | str, Encounter: Typing.Optional[EncounterManager.CombatEncounter] = None) -> list[ResolvedTarget]:
        ResolvedList: list[ResolvedTarget] = []
        for Token in TargetTokens:
            if not Token.strip():
                continue

            Result: Typing.Optional[ResolvedTarget] = await self.ResolveSingleTarget(Token, ChannelID = ChannelID, Encounter = Encounter)
            if (Result is not None):
                ResolvedList.append(Result)

        return ResolvedList
