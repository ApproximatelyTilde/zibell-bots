import base64 as Base64Library
import os     as OperatingSystem
import sys    as System

WORKSPACE_ROOT: str = OperatingSystem.path.abspath(OperatingSystem.path.join(OperatingSystem.path.dirname(__file__), ".."))
if (WORKSPACE_ROOT not in System.path):
    System.path.insert(0, WORKSPACE_ROOT)

FAKE_BOT_TOKEN: str = Base64Library.b64encode(b"123456789012345678").decode("utf-8").rstrip("=") + ".AAAAAA.BBBBBBBBBBBBBBBBBBBBBBBBBBB"

DEFAULT_TEST_ENVIRONMENT_VARIABLES: dict[str, str] = {
    "ENVIRONMENT"      : "development",
    "SECRET_KEY"       : "TestSecretKeyForTestingPurpose12345",
    "LOG_LEVEL"        : "DEBUG",
    "DISCORD_BOT_TOKEN": FAKE_BOT_TOKEN,
    "DISCORD_CLIENT_ID": "123456789012345678",
    "DISCORD_GUILD_ID" : "123456789012345678",
    "PLATFORM_API_URL" : "http://localhost:8000/_Internal/"
}

for EnvironmentKey, EnvironmentValue in DEFAULT_TEST_ENVIRONMENT_VARIABLES.items():
    if (EnvironmentKey not in OperatingSystem.environ):
        OperatingSystem.environ[EnvironmentKey] = EnvironmentValue
