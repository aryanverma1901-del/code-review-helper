def capitalize_words(text):
    """Upper-case the first letter of each space-separated word in text."""
    return " ".join(word[:1].upper() + word[1:] for word in text.split(" "))
