"""Closed P0 tool vocabulary and strict JSON argument parsing."""
from dataclasses import dataclass
from .config import instance_id

METRICS = frozenset({"CPUUtilization", "StatusCheckFailed", "NetworkIn", "NetworkOut"})


@dataclass(frozen=True)
class Discovery:
    name_query: str
    max_results: int


@dataclass(frozen=True)
class Health:
    instance_id: str


@dataclass(frozen=True)
class Metrics:
    instance_id: str
    metric_names: tuple[str, ...]
    window_minutes: int
    period_seconds: int


def parse(name: str, args: object) -> Discovery | Health | Metrics:
    if not isinstance(args, dict):
        raise ValueError("Expected a JSON object")
    if name == "list_ec2_instances":
        if args.keys() - {"name_query", "max_results"}:
            raise ValueError("Unexpected discovery argument")
        query = args.get("name_query", "")
        limit = args.get("max_results", 10)
        if not isinstance(query, str) or len(query) > 100:
            raise ValueError("Invalid name query")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Invalid discovery limit")
        return Discovery(query, limit)
    if name == "get_instance_health" and args.keys() == {"instance_id"}:
        return Health(instance_id(args["instance_id"]))
    if name != "get_instance_metrics" or args.keys() - {
        "instance_id", "metric_names", "window_minutes", "period_seconds"
    }:
        raise ValueError("Unsupported tool or arguments")
    target = instance_id(args.get("instance_id"))
    names = args.get("metric_names")
    if not isinstance(names, list) or not 1 <= len(names) <= 4:
        raise ValueError("Expected one to four metrics")
    if any(not isinstance(n, str) or n not in METRICS for n in names) or len(set(names)) != len(names):
        raise ValueError("Unknown or duplicate metric")
    window = args.get("window_minutes", 60)
    period = args.get("period_seconds", 300)
    if type(window) is not int or window not in (15, 60, 180, 1440):
        raise ValueError("Unsupported lookback window")
    if type(period) is not int or period != 300:
        raise ValueError("Only five-minute aggregation is configured")
    return Metrics(target, tuple(names), window, period)
