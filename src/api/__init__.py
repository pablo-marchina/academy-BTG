import importlib


def __getattr__(name):
    if name == "auth":
        return importlib.import_module(".auth", __name__)
    raise AttributeError(name)


__all__ = ["auth"]
