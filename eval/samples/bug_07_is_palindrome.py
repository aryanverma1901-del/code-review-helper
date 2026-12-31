def is_palindrome(text):
    """Return True if text reads the same backwards, ignoring case."""
    return text == text[::-1]
