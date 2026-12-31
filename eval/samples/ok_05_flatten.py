def flatten(nested):
    """Return one flat list from a list of lists (one level deep)."""
    result = []
    for inner in nested:
        result.extend(inner)
    return result
