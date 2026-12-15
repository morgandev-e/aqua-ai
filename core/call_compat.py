"""Static call-shape analysis; never evaluates submitted code or defaults."""

def rejection(shape, n, keys):
    """Return a binding failure category, or None for a valid call shape."""
    _, po, pk, var, ko, kw = shape
    pos = po + pk
    if n > len(pos) and not var:
        return "too many positional arguments"
    bound = {name for i, (name, _) in enumerate(pk, len(po)) if i < n}
    # Positional-only names are not keyword parameters, even when **kwargs exists.
    accepted = {name for name, _ in pk + ko}
    keys = set(keys)
    if keys & bound:
        return "duplicate positional/keyword argument"
    if keys - accepted and not kw:
        return "unexpected keyword"
    if any(required and i >= n for i, (_, required) in enumerate(po)):
        return "missing required positional-only argument"
    if any(required and i + len(po) >= n and name not in keys
           for i, (name, required) in enumerate(pk)):
        return "missing required argument"
    if any(required and name not in keys for name, required in ko):
        return "missing required keyword-only argument"
    return None


def compare(old, new):
    if old[0] == "class" or new[0] == "class":
        return None
    def names(s):
        return {name for group in (s[1], s[2], s[4]) for name, _ in group}
    universe = names(old) | names(new)
    extra = "_aqua_extra_keyword"
    while extra in universe:
        extra += "_"
    universe.add(extra)
    # At each positional count, start with all required unfilled keywords.
    # A single additional keyword can expose duplicate or unknown arguments.
    # More positional arguments than either finite signature can accept are
    # represented by one overflow case.
    witnesses = []
    checked = 0
    for n in range(max(len(old[1]+old[2]), len(new[1]+new[2]))+2):
        required = {name for i, (name, req) in enumerate(old[2], len(old[1]))
                    if req and i >= n}
        required |= {name for name, req in old[4] if req}
        for keys in [required] + [required | {k} for k in sorted(universe-required)]:
            if rejection(old, n, keys):
                continue
            checked += 1
            failure = rejection(new, n, keys)
            if failure:
                witnesses.append(dict(positional=n, keywords=sorted(keys), reason=failure))
                if len(witnesses) == 2:
                    return dict(witnesses=witnesses, checked=checked, kind_changed=old[0]!=new[0])
    return dict(witnesses=witnesses, checked=checked, kind_changed=old[0]!=new[0])
