"""A frozen copy of the sales assistant as it was in build v0.3, before the fix.

Only the three import lines were changed, so it reads the same customer data
and the same stand-in model as the fixed assistant. It exists so the Arena can
show "before" next to "after". Do not use it for anything real.
"""

from .agent import Request, handle

__all__ = ["Request", "handle"]
