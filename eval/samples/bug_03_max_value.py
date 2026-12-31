def max_value(numbers):
    """Return the largest number in a non-empty list."""
    best = 0
    for n in numbers:
        if n > best:
            best = n
    return best
