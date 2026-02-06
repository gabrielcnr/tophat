"""Cross-platform clipboard utilities."""

import pyperclip


def get_clipboard() -> str:
    """Get the current clipboard content.

    Returns:
        The clipboard content as a string.

    Raises:
        RuntimeError: If clipboard access fails.
    """
    try:
        return pyperclip.paste()
    except pyperclip.PyperclipException as e:
        raise RuntimeError(f"Failed to read clipboard: {e}") from e


def set_clipboard(content: str) -> None:
    """Set the clipboard content.

    Args:
        content: The content to copy to clipboard.

    Raises:
        RuntimeError: If clipboard access fails.
    """
    try:
        pyperclip.copy(content)
    except pyperclip.PyperclipException as e:
        raise RuntimeError(f"Failed to write clipboard: {e}") from e
