"""Trusted operator configuration. No credential discovery or dotenv autoload."""
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass


def instance_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"i-(?:[0-9a-f]{8}|[0-9a-f]{17})", value):
        raise ValueError("Invalid EC2 instance ID")
    return value


@dataclass(frozen=True)
class Scope:
    account_id: str
    region: str
    instances: frozenset[str]

    def __post_init__(self) -> None:
        if self.region != "us-east-1":
            raise ValueError("Region outside approved project configuration")
        if self.account_id and not re.fullmatch(r"[0-9]{12}", self.account_id):
            raise ValueError("Expected a twelve-digit account ID")
        if self.instances and not self.account_id:
            raise ValueError("Instance scope requires an account")
        object.__setattr__(self, "instances", frozenset(instance_id(i) for i in self.instances))

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Scope":
        env = os.environ if env is None else env
        ids = env.get("SENTINEL_INSTANCE_IDS", "")
        return cls(env.get("SENTINEL_ACCOUNT_ID", ""), env.get("SENTINEL_REGION", "us-east-1"),
                   frozenset(item.strip() for item in ids.split(",")) if ids else frozenset())
