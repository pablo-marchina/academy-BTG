def __getattr__(name):
    if name == "auth":
        from . import auth

        return auth
    raise AttributeError(name)


__all__ = ["auth"]
