from __future__ import annotations

from typing import Any

import miniworlds.tools.method_caller as method_caller


def _iter_message_methods(event_registry, message: str):
    iter_message_methods = getattr(event_registry, "iter_message_methods", None)
    if callable(iter_message_methods):
        return iter_message_methods(message)
    return tuple(event_registry.copy_message_methods(message))


def _iter_generic_message_methods(event_registry):
    iter_generic_message_methods = getattr(
        event_registry,
        "iter_generic_message_methods",
        None,
    )
    if callable(iter_generic_message_methods):
        return iter_generic_message_methods()
    return tuple(event_registry.copy_generic_message_methods())


class EventMessageDispatcher:
    """Dispatch exact messages and let the world observe them through its generic route."""

    def __init__(self, event_registry):
        self.event_registry = event_registry

    def dispatch(self, event: str, data: Any) -> None:
        message = data
        payload = None
        if isinstance(data, tuple) and len(data) == 2:
            message, payload = data

        message_methods = _iter_message_methods(self.event_registry, message)
        world = getattr(self.event_registry, "world", None)
        world_has_exact_handler = False
        if message_methods:
            handler_data = message if payload is None else payload
            for method in message_methods:
                method_caller.call_method(method, (handler_data,))
                if world is not None and getattr(method, "__self__", None) is world:
                    world_has_exact_handler = True

        for method in _iter_generic_message_methods(self.event_registry):
            if message_methods and (
                world_has_exact_handler or world is None or getattr(method, "__self__", None) is not world
            ):
                continue
            if event == method.__name__:
                method_caller.call_method(method, (message,))
