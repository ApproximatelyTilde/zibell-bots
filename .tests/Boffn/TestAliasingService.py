import typing                           as Typing
import pytest                           as Pytest
import Boffn.Services.AliasingService   as Aliasing

class TestAliasingService:
    def TestSetAndGetUserSnippet(self) -> None:
        ServiceInstance: Aliasing.AliasingService = Aliasing.AliasingService()
        Entry          : Aliasing.SnippetEntry    = ServiceInstance.SetUserSnippet(100, "Bless", "1d4")
        assert (Entry.Name == "bless")
        assert (Entry.Content == "1d4")

        Found: Typing.Optional[Aliasing.SnippetEntry] = ServiceInstance.GetSnippet("bless", 100)
        assert (Found is not None)
        assert (Found.Content == "1d4")

    def TestDeleteUserSnippet(self) -> None:
        ServiceInstance: Aliasing.AliasingService = Aliasing.AliasingService()
        ServiceInstance.SetUserSnippet(100, "Adv", "kh1")
        assert (ServiceInstance.DeleteUserSnippet(100, "adv") is True)
        assert (ServiceInstance.GetSnippet("adv", 100) is None)
        assert (ServiceInstance.DeleteUserSnippet(100, "adv") is False)

    def TestServerSnippetLifecycle(self) -> None:
        ServiceInstance: Aliasing.AliasingService = Aliasing.AliasingService()
        ServiceInstance.SetServerSnippet(500, 100, "Guidance", "1d4")
        Found: Typing.Optional[Aliasing.SnippetEntry] = ServiceInstance.GetSnippet("guidance", 200, ServerID = 500)
        assert (Found is not None)
        assert (Found.Content == "1d4")
        assert (len(ServiceInstance.ListServerSnippets(500)) == 1)
        assert (ServiceInstance.DeleteServerSnippet(500, "guidance") is True)
        assert (ServiceInstance.GetSnippet("guidance", 200, ServerID = 500) is None)

    def TestCollaboratorSnippetAccess(self) -> None:
        ServiceInstance: Aliasing.AliasingService = Aliasing.AliasingService()
        Entry          : Aliasing.SnippetEntry    = ServiceInstance.SetUserSnippet(100, "Smite", "2d8")
        Entry.CollaboratorIDs.append("200")
        ServiceInstance.IndexCollaboratorSnippet(Entry)

        Found: Typing.Optional[Aliasing.SnippetEntry] = ServiceInstance.GetSnippet("smite", 200)
        assert (Found is not None)
        assert (Found.Content == "2d8")
        assert (ServiceInstance.ExpandSnippets("1d20 smite", 200) == "1d20 2d8")
