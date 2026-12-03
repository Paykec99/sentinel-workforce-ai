from dataclasses import dataclass

from .config import Scope
from .schemas import Discovery, Health, Metrics, parse


@dataclass(frozen=True)
class AuthorizedRead:
    account_id: str
    region: str
    instance_ids: frozenset[str]
    arguments: Discovery | Health | Metrics


def authorize(scope: Scope, name: str, arguments: object) -> AuthorizedRead:
    """Bind a validated read to operator-approved resources before any backend call."""
    request = parse(name, arguments)
    if not scope.account_id or not scope.instances:
        raise PermissionError("No authorized resources")
    targets = scope.instances
    if isinstance(request, (Health, Metrics)):
        if request.instance_id not in targets:
            raise PermissionError("Instance outside authorized scope")
        targets = frozenset({request.instance_id})
    return AuthorizedRead(scope.account_id, scope.region, targets, request)
