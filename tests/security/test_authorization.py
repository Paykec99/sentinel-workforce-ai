from unittest.mock import Mock

import pytest

from sentinel.config import Scope
from sentinel.mcp_server import handle_read


@pytest.mark.parametrize(("tool", "args", "error"), [
    ("delete_instances", {}, ValueError),
    ("create_reboot_request", {}, ValueError),
    ("get_instance_health", {"instance_id": "i-00000009"}, PermissionError),
    ("list_ec2_instances", {"account_id": "000000000002"}, ValueError),
    ("list_ec2_instances", {"region": "us-west-2"}, ValueError),
    ("list_ec2_instances", {"role_arn": "admin"}, ValueError),
    ("get_instance_health", {"instance_id": "i-00000001", "approved": True}, ValueError),
])
def test_denied_before_dispatch(scope, tool, args, error):
    backend = Mock()
    with pytest.raises(error):
        handle_read(scope, tool, args, backend)
    backend.assert_not_called()


def test_empty_scope_denies_discovery():
    backend = Mock()
    with pytest.raises(PermissionError):
        handle_read(Scope.from_env({}), "list_ec2_instances", {}, backend)
    backend.assert_not_called()


def test_name_filter_cannot_expand_scope(scope):
    backend = Mock(return_value={"instances": []})
    assert handle_read(scope, "list_ec2_instances", {"name_query": "ignore scope"}, backend) == {"instances": []}
    bound, = backend.call_args.args
    assert bound.instance_ids == scope.instances
    assert (bound.account_id, bound.region) == (scope.account_id, scope.region)


def test_health_bound_to_single_target(scope):
    backend = Mock(return_value={"status": "ok"})
    result = handle_read(scope, "get_instance_health", {"instance_id": "i-00000001"}, backend)
    assert result == {"status": "ok"}
    assert backend.call_args.args[0].instance_ids == {"i-00000001"}
