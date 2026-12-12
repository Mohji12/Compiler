"""
Base64 encoding and decoding utilities for Judge0 API integration.
Required due to encoding errors with plain-text submission in local testing.
"""
import base64
from typing import Optional


def encode_to_base64(text: str) -> str:
    """
    Encode a UTF-8 string to Base64.

    Args:
        text: UTF-8 string to encode

    Returns:
        Base64 encoded string

    Raises:
        ValueError: If encoding fails
    """
    if text is None:
        return ""
    try:
        # Encode to UTF-8 bytes, then to Base64
        utf8_bytes = text.encode("utf-8")
        base64_bytes = base64.b64encode(utf8_bytes)
        return base64_bytes.decode("utf-8")
    except Exception as e:
        raise ValueError(f"Failed to encode to Base64: {e}")


def decode_from_base64(base64_string: Optional[str]) -> str:
    """
    Decode a Base64 string to UTF-8.

    Args:
        base64_string: Base64 encoded string (or None/empty)

    Returns:
        Decoded UTF-8 string, or empty string if input is None/empty

    Raises:
        ValueError: If decoding fails
    """
    if not base64_string:
        return ""
    try:
        # Decode from Base64 to bytes, then to UTF-8 string
        base64_bytes = base64_string.encode("utf-8")
        utf8_bytes = base64.b64decode(base64_bytes)
        return utf8_bytes.decode("utf-8")
    except Exception as e:
        raise ValueError(f"Failed to decode from Base64: {e}")


def safe_decode_from_base64(base64_string: Optional[str]) -> str:
    """
    Safely decode a Base64 string to UTF-8.
    Returns original string if decoding fails instead of raising.

    Args:
        base64_string: Base64 encoded string (or None/empty)

    Returns:
        Decoded UTF-8 string, or original string if decoding fails
    """
    if not base64_string:
        return ""
    try:
        return decode_from_base64(base64_string)
    except ValueError:
        # Return original string if decoding fails
        return base64_string
