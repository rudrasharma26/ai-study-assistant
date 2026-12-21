"""Compare snapshots without merging grades, deleting lessons or writing to storage."""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Comparison:
    local_only: tuple[str, ...]
    cloud_only: tuple[str, ...]
    changed: tuple[str, ...]
    workspace_changed: bool
    revision: str | None
    local_snapshot: int


def compare(local, cloud, revision):
    # Saved tuples (passages and messages) return as lists after a JSON round trip.
    snapshot = json.dumps(local, ensure_ascii=False, sort_keys=True)
    local = json.loads(snapshot)
    here = {x["id"]: x for x in local["lessons"]}
    there = {x["id"]: x for x in cloud["lessons"]}
    return Comparison(
        tuple(x["title"] for k, x in here.items() if k not in there),
        tuple(x["title"] for k, x in there.items() if k not in here),
        tuple(x["title"] for k, x in here.items() if k in there and x != there[k]),
        {k: v for k, v in local.items() if k != "lessons"}
        != {k: v for k, v in cloud.items() if k != "lessons"},
        revision,
        hash(snapshot),
    )
