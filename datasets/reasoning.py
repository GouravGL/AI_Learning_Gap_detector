"""Stable instructional groupings for generated templates that exercise the same operation.

Identifiers of shipped questions remain unchanged. The groups govern practice spacing,
follow-up selection and adaptive transitions, so small variations do not force promotion.
"""

OVERLAPS = {
    "arrays": {
        "read-indexed-slot": ("1-0", "1-2", "1-4"),
    },
    "db-joins": {"outer-row-preservation": ("3-0", "3-10")},
    "db-null": {"count-known-cells": ("1-1", "2-0", "2-10")},
    "db-transactions": {"restore-transaction-state": ("2-0", "3-0")},
    "net-prefix": {"usable-host-count": ("2-0", "2-10")},
    "net-window": {"binding-window": ("2-0", "3-10")},
    "py-index": {"track-shifted-index": ("2-0", "2-1")},
}

_GROUPS = {
    f"concept-v1-{topic}-{family}": f"{topic}/{operation}"
    for topic, operations in OVERLAPS.items()
    for operation, members in operations.items()
    for family in members
}


# Shared skills across the v1 catalogue and the executable subject models.
_GROUPS.update({
    "concept-v1-arrays-1-1":"reason-arrays-value-1",
    "concept-v1-operators-1-0":"reason-operators-value-0",
    "concept-v1-loops-1-0":"reason-loops-value-0",
    "concept-v1-py-ranges-1-0":"reason-py-ranges-value-1",
    "concept-v1-ml-errors-1-0":"reason-ml-errors-value-2",
    "concept-v1-net-prefix-1-20":"reason-net-prefix-value-0",
    "concept-v1-net-window-2-0":"reason-net-window-value-0",
    "concept-v1-net-window-3-10":"reason-net-window-value-0",
    "concept-v1-db-null-1-1":"reason-db-null-value-1",
    "concept-v1-db-null-2-0":"reason-db-null-value-1",
    "concept-v1-db-null-2-10":"reason-db-null-value-1",
})

def reasoning_family(family):
    return _GROUPS.get(family, family)
