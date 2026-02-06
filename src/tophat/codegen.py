"""Human-readable code generation for transfers."""

import secrets

# Word lists for generating memorable codes
# These are common, easy-to-spell English words
ADJECTIVES = [
    "amber", "azure", "bold", "brave", "bright", "calm", "clear", "cool",
    "coral", "crisp", "dawn", "deep", "eager", "early", "fair", "fast",
    "fine", "firm", "free", "fresh", "glad", "gold", "good", "grand",
    "gray", "green", "happy", "hardy", "keen", "kind", "light", "loud",
    "lucky", "merry", "mild", "neat", "nice", "noble", "pale", "plain",
    "proud", "pure", "quick", "quiet", "rapid", "ready", "red", "rich",
    "ripe", "rosy", "safe", "sharp", "shiny", "short", "silver", "simple",
    "slim", "smart", "smooth", "snowy", "soft", "solid", "stark", "steady",
    "still", "stout", "sunny", "super", "sweet", "swift", "tall", "tame",
    "tidy", "tiny", "true", "vivid", "warm", "white", "wide", "wild",
    "wise", "witty", "young", "zesty",
]

NOUNS = [
    "apple", "arrow", "badge", "beach", "bear", "bird", "bloom", "boat",
    "book", "branch", "bread", "bridge", "brook", "cabin", "cake", "canyon",
    "castle", "cave", "cedar", "cherry", "cliff", "cloud", "coast", "coral",
    "crane", "creek", "crown", "dawn", "delta", "desert", "dew", "dock",
    "dome", "dove", "dragon", "dream", "drift", "dune", "eagle", "earth",
    "ember", "falcon", "fern", "field", "fire", "fish", "flame", "flower",
    "fog", "forest", "fort", "fox", "frost", "garden", "gate", "gem",
    "glacier", "glade", "globe", "grove", "harbor", "hawk", "heart", "hill",
    "honey", "horse", "island", "jade", "lake", "leaf", "light", "lily",
    "lion", "maple", "meadow", "mesa", "moon", "moss", "nest", "oak",
    "ocean", "olive", "owl", "palm", "path", "peak", "pearl", "pine",
    "plain", "planet", "pond", "rain", "raven", "reef", "ridge", "river",
    "robin", "rock", "rose", "sage", "sail", "sand", "sea", "shadow",
    "shell", "shore", "sky", "snow", "spark", "spring", "star", "stone",
    "storm", "stream", "sun", "thunder", "tide", "tiger", "trail", "tree",
    "valley", "wave", "willow", "wind", "wing", "wolf", "wood",
]


def generate_code(num_words: int = 3) -> str:
    """Generate a human-readable transfer code.

    Args:
        num_words: Number of words in the code (default 3).

    Returns:
        A hyphen-separated code like "brave-tiger-moon".
    """
    words = []
    # Alternate between adjectives and nouns for natural phrases
    for i in range(num_words):
        if i % 2 == 0:
            words.append(secrets.choice(ADJECTIVES))
        else:
            words.append(secrets.choice(NOUNS))
    return "-".join(words)


def validate_code(code: str) -> bool:
    """Validate that a code has the expected format.

    Args:
        code: The code to validate.

    Returns:
        True if valid, False otherwise.
    """
    parts = code.split("-")
    if len(parts) < 2:
        return False
    # Just check it's lowercase words separated by hyphens
    return all(part.isalpha() and part.islower() for part in parts)
