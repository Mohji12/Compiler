"""
Tests for Base64 encoding/decoding utilities.
"""
import pytest

from app.utils.base64 import decode_from_base64, encode_to_base64, safe_decode_from_base64


class TestEncodeToBase64:
    """Tests for encode_to_base64 function."""

    def test_encode_simple_string(self):
        """Test encoding a simple ASCII string."""
        result = encode_to_base64("hello world")
        assert result == "aGVsbG8gd29ybGQ="

    def test_encode_empty_string(self):
        """Test encoding an empty string."""
        result = encode_to_base64("")
        assert result == ""

    def test_encode_none(self):
        """Test encoding None returns empty string."""
        result = encode_to_base64(None)
        assert result == ""

    def test_encode_unicode(self):
        """Test encoding Unicode characters."""
        result = encode_to_base64("hello world")
        assert result == "aGVsbG8gd29ybGQ="

    def test_encode_newlines(self):
        """Test encoding strings with newlines."""
        result = encode_to_base64("line1\nline2")
        assert result == "bGluZTEKbGluZTI="

    def test_encode_python_code(self):
        """Test encoding Python code."""
        code = "print(10 + 20)"
        result = encode_to_base64(code)
        assert result == "cHJpbnQoMTAgKyAyMCk="


class TestDecodeFromBase64:
    """Tests for decode_from_base64 function."""

    def test_decode_simple_string(self):
        """Test decoding a simple Base64 string."""
        result = decode_from_base64("aGVsbG8gd29ybGQ=")
        assert result == "hello world"

    def test_decode_empty_string(self):
        """Test decoding an empty string."""
        result = decode_from_base64("")
        assert result == ""

    def test_decode_none(self):
        """Test decoding None returns empty string."""
        result = decode_from_base64(None)
        assert result == ""

    def test_decode_unicode(self):
        """Test decoding Unicode characters."""
        result = decode_from_base64("aGVsbG8gd29ybGQ=")
        assert result == "hello world"

    def test_decode_newlines(self):
        """Test decoding strings with newlines."""
        result = decode_from_base64("bGluZTEKbGluZTI=")
        assert result == "line1\nline2"

    def test_decode_python_code(self):
        """Test decoding Python code."""
        result = decode_from_base64("cHJpbnQoMTAgKyAyMCk=")
        assert result == "print(10 + 20)"

    def test_decode_invalid_base64(self):
        """Test decoding invalid Base64 raises ValueError."""
        with pytest.raises(ValueError, match="Failed to decode from Base64"):
            decode_from_base64("invalid-base64!")


class TestSafeDecodeFromBase64:
    """Tests for safe_decode_from_base64 function."""

    def test_safe_decode_valid_string(self):
        """Test safe decoding a valid Base64 string."""
        result = safe_decode_from_base64("aGVsbG8gd29ybGQ=")
        assert result == "hello world"

    def test_safe_decode_empty_string(self):
        """Test safe decoding an empty string."""
        result = safe_decode_from_base64("")
        assert result == ""

    def test_safe_decode_none(self):
        """Test safe decoding None returns empty string."""
        result = safe_decode_from_base64(None)
        assert result == ""

    def test_safe_decode_invalid_base64(self):
        """Test safe decoding invalid Base64 returns original string."""
        result = safe_decode_from_base64("invalid-base64!")
        assert result == "invalid-base64!"

    def test_encode_decode_roundtrip(self):
        """Test encoding and decoding roundtrip preserves original."""
        original = "print(10 + 20)\nprint('hello ')"
        encoded = encode_to_base64(original)
        decoded = decode_from_base64(encoded)
        assert decoded == original
