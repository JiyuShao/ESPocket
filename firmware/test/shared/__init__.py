"""Shared Host/Device interaction contracts and scenario entry points."""

from .protocol import (
    DEVICE_OPERATIONS,
    DEVICE_OPERATION_ALIASES,
    HOST_CONTROL_OPERATIONS,
    normalize_evidence,
    normalize_snapshot,
)

__all__ = [
    'DEVICE_OPERATIONS',
    'HOST_CONTROL_OPERATIONS',
    'normalize_evidence',
    'normalize_snapshot',
]
