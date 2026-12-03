"""Application boundary for a future MCP adapter. No transport or AWS backend."""
from collections.abc import Callable
from typing import TypeVar

from .authorization import AuthorizedRead, authorize
from .config import Scope

Result = TypeVar("Result")


def handle_read(scope: Scope, tool: str, arguments: object,
                backend: Callable[[AuthorizedRead], Result]) -> Result:
    """The trusted backend receives only a scope-bound, validated request."""
    return backend(authorize(scope, tool, arguments))
