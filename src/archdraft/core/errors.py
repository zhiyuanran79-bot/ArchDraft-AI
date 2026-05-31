"""ArchDraft-AI exception hierarchy."""


class ArchDraftError(Exception):
    """Base exception for all ArchDraft-AI errors."""


class ValidationError(ArchDraftError):
    """Invalid input data (building model, config, etc.)."""


class GenerationError(ArchDraftError):
    """Failure during DXF generation for a specific sheet."""

    def __init__(self, sheet_id: str, message: str, cause: Exception | None = None) -> None:
        self.sheet_id = sheet_id
        self.cause = cause
        super().__init__(f"[{sheet_id}] {message}" + (f" ({cause})" if cause else ""))


class ConfigurationError(ArchDraftError):
    """Invalid configuration or rule pack."""


class RenderError(ArchDraftError):
    """Error during low-level DXF rendering operations."""
