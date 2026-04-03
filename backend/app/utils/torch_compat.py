from __future__ import annotations

from typing import Any


def enable_torch_checkpoint_compat() -> None:
    """Keep older Ultralytics checkpoints loadable on newer PyTorch releases."""
    try:
        import torch
    except ImportError:
        return

    if getattr(torch.load, "_leaf_check_patched", False):
        return

    original_torch_load = torch.load

    def patched_torch_load(*args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("weights_only", False)
        return original_torch_load(*args, **kwargs)

    patched_torch_load._leaf_check_patched = True  # type: ignore[attr-defined]
    torch.load = patched_torch_load
