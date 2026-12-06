"""Extension contracts only. No connected workspace is configured in the PoV."""
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from .studio_contract import Format


class Workspace(StrEnum):
    GOOGLE_SHEETS = "google_sheets"
    GOOGLE_SLIDES = "google_slides"
    GOOGLE_DRIVE = "google_drive"
    MICROSOFT_365 = "microsoft_365"
    SHAREPOINT = "sharepoint"


@dataclass(frozen=True)
class ApprovedTransfer:
    """A future server-side authorization gate must issue this scoped grant."""
    workspace: Workspace
    destination_id: str
    artifact_sha256: str
    approval_reference: str


class WorkspaceProvider(Protocol):
    """Future adapters must verify grant, authenticated destination and artifact digest."""
    workspace: Workspace
    formats: frozenset[Format]

    def transfer(self, grant: ApprovedTransfer, artifact: bytes, format: Format) -> str:
        """Return the opaque remote object reference after an authorized transfer."""
        ...


def configured_providers() -> tuple[WorkspaceProvider, ...]:
    """The local synthetic release exposes no connected adapters."""
    return ()
