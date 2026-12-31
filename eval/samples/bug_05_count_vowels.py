def count_vowels(text):
    """Count the vowels (a, e, i, o, u) in text, ignoring case."""
    count = 0
    for ch in text:
        if ch in "aeiou":
            count += 1
    return count
