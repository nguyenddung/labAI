from __future__ import annotations

import os
from typing import Any

try:
    from langfuse import get_client, observe
    from langfuse.decorators import langfuse_context

    LANGFUSE_SDK_AVAILABLE = True
except ImportError:  # pragma: no cover - chỉ dùng khi chưa cài requirements
    LANGFUSE_SDK_AVAILABLE = False

    def observe(*args: Any, **kwargs: Any):
        def decorator(func):
            return func

        return decorator

    class _DummyContext:
        def update_current_trace(self, **kwargs: Any) -> None:
            return None

        def update_current_generation(self, **kwargs: Any) -> None:
            return None

        def update_current_observation(self, **kwargs: Any) -> None:
            return None

        def get_prompt(self, *args: Any, **kwargs: Any) -> Any:
            return None

        def flush(self) -> None:
            return None

    langfuse_context = _DummyContext()  # type: ignore

    def get_client():  # type: ignore
        return _DummyContext()


def tracing_enabled() -> bool:
    return LANGFUSE_SDK_AVAILABLE and bool(
        os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
    )


class LangfuseTracingAdapter:
    """Adapter unifying get_client() (for prompts) and langfuse_context (for trace metadata)."""

    def get_prompt(self, *args: Any, **kwargs: Any) -> Any:
        if tracing_enabled():
            try:
                return get_client().get_prompt(*args, **kwargs)
            except Exception:
                return None
        return None

    def update_current_trace(self, **kwargs: Any) -> None:
        if tracing_enabled():
            try:
                langfuse_context.update_current_trace(**kwargs)
            except Exception:
                pass

    def update_current_generation(self, **kwargs: Any) -> None:
        if tracing_enabled():
            try:
                if hasattr(langfuse_context, "update_current_generation"):
                    langfuse_context.update_current_generation(**kwargs)
                elif hasattr(langfuse_context, "update_current_observation"):
                    langfuse_context.update_current_observation(**kwargs)
            except Exception:
                pass

    def flush(self) -> None:
        if tracing_enabled():
            try:
                if hasattr(langfuse_context, "flush"):
                    langfuse_context.flush()
                client = get_client()
                if hasattr(client, "flush"):
                    client.flush()
            except Exception:
                pass


_adapter = LangfuseTracingAdapter()


def get_langfuse_client() -> LangfuseTracingAdapter:
    return _adapter


def flush_tracing() -> None:
    _adapter.flush()
