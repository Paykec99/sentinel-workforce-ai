import pytest

from sentinel.config import Scope, instance_id
from sentinel.schemas import Discovery, Metrics, parse

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("setting", [
    {"SENTINEL_REGION": "eu-west-1"}, {"SENTINEL_ACCOUNT_ID": "lab-dev"},
    {"SENTINEL_INSTANCE_IDS": "i-00000001"},
    {"SENTINEL_ACCOUNT_ID": "000000000001", "SENTINEL_INSTANCE_IDS": "*"},
])
def test_invalid_config(setting):
    with pytest.raises(ValueError):
        Scope.from_env(setting)


@pytest.mark.parametrize("value", ["i-0000000", "i-AAAAAAAA", "i-00000001\n", 123, None])
def test_invalid_resource(value):
    with pytest.raises(ValueError):
        instance_id(value)


def test_defaults():
    assert parse("list_ec2_instances", {}) == Discovery("", 10)
    assert parse("get_instance_metrics", {"metric_names": ["NetworkOut"], "instance_id": "i-00000001"}) == Metrics(
        "i-00000001", ("NetworkOut",), 60, 300)


@pytest.mark.parametrize("args", [{"max_results": True}, {"max_results": 0}, {"max_results": 21},
                                  {"name_query": "a" * 101}, {"name_query": None}, []])
def test_discovery_arguments(args):
    with pytest.raises(ValueError):
        parse("list_ec2_instances", args)


@pytest.mark.parametrize("overrides", [
    {"metric_names": []}, {"metric_names": "NetworkIn"}, {"metric_names": ["NetworkIn"] * 2},
    {"metric_names": [["NetworkIn"]]}, {"metric_names": ["Memory"]}, {"period_seconds": 60},
    {"period_seconds": 300.0}, {"window_minutes": 24}, {"window_minutes": 60.0},
])
def test_metric_arguments(overrides):
    args = {"instance_id": "i-00000001", "metric_names": ["CPUUtilization"]}
    with pytest.raises(ValueError):
        parse("get_instance_metrics", args | overrides)
