import sys

sys.dont_write_bytecode = True

import importlib

_SUBMODULES = frozenset(
    {
        "_shared",
        "file_path_vcs",
        "subagent_swarm",
        "shell_command",
        "slash_worker_gates",
    }
)

__all__ = sorted(_SUBMODULES)


def __getattr__(name: str):
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if name in _SUBMODULES:
        mod = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBMODULES)
