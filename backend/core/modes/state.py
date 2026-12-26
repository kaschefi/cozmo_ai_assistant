"""Shared runtime state for the MoKa Web API."""

_CURRENT_MODEL_MODE = "local"


def get_model_mode() -> str:
    """Returns the active default model provider ('local' or 'cloud')."""
    return _CURRENT_MODEL_MODE


def set_model_mode(provider: str) -> str:
    """Updates and returns the active default model provider ('local' or 'cloud')."""
    global _CURRENT_MODEL_MODE
    clean_provider = provider.lower().strip()
    if clean_provider not in ("local", "cloud"):
        raise ValueError("Provider must be 'local' or 'cloud'.")
    _CURRENT_MODEL_MODE = clean_provider
    return _CURRENT_MODEL_MODE
