from .permissions import is_allowed, required_scopes

def check_scope(instance, name: str, attr):
    try:
        scopes = object.__getattribute__(instance, "_scopes")
    except AttributeError:
        return attr

    if scopes is None:
        return attr

    if not (callable(attr) and not name.startswith("_")):
        return attr

    cache = object.__getattribute__(instance, "_scope_cache")
    allowed = cache.get(name)

    if allowed is None:
        allowed = is_allowed(name, scopes)
        cache[name] = allowed

    if not allowed:
        if getattr(instance, "_manual"):
            message = f"In manual mode only 'request_login' and 'verify_login' are available; '{name}' is not available."
            raise PermissionError(message)

        needed = required_scopes(name)
        if not needed:
            message = f"Access denied: '{name}' has no scope defined."
            raise PermissionError(message)

        message = f"Access denied: '{name}' requires {sorted(str(s) for s in needed)}"
        raise PermissionError(message)

    return attr

class ScopeGuard:
    def __getattribute__(self, name: str):
        attr = object.__getattribute__(self, name)
        return check_scope(self, name, attr)