"""Tests for text chunking logic."""

import pytest

from app.rag.chunkers import SimpleTextChunker, extract_section_from_text


def test_chunker_basic():
    """Test basic chunking functionality."""
    chunker = SimpleTextChunker(chunk_size=100, chunk_overlap=20)

    text = "This is a test. " * 20  # ~300 chars
    chunks = list(chunker.chunk_text(text))

    assert len(chunks) > 1
    assert all("text" in chunk for chunk in chunks)
    assert all(len(chunk["text"]) <= 150 for chunk in chunks)  # Some tolerance


def test_chunker_overlap():
    """Test that chunks have overlap."""
    chunker = SimpleTextChunker(chunk_size=100, chunk_overlap=30)

    text = "First sentence here. Second sentence here. Third sentence here. " * 5
    chunks = list(chunker.chunk_text(text))

    if len(chunks) > 1:
        # Check that some content overlaps
        for i in range(len(chunks) - 1):
            chunk1_end = chunks[i]["text"][-30:]
            chunk2_start = chunks[i + 1]["text"][:30]
            # There should be some common words
            assert any(word in chunk2_start for word in chunk1_end.split()[-5:])


def test_chunker_short_text():
    """Test chunking of text shorter than chunk size."""
    chunker = SimpleTextChunker(chunk_size=500, chunk_overlap=100)

    text = "This is a short text that fits in one chunk."
    chunks = list(chunker.chunk_text(text))

    assert len(chunks) == 1
    assert chunks[0]["text"] == text


def test_chunker_with_paragraphs():
    """Test chunking respects paragraph boundaries."""
    chunker = SimpleTextChunker(chunk_size=200, chunk_overlap=50)

    text = """First paragraph with some content.

Second paragraph with different content.

Third paragraph with more content."""

    chunks = list(chunker.chunk_text(text))

    assert len(chunks) >= 1
    # Verify paragraphs are somewhat preserved
    for chunk in chunks:
        assert chunk["text"].strip()


def test_extract_section_numbered():
    """Test section extraction from numbered heading."""
    text = "1. Introduction\n\nThis policy covers..."
    section = extract_section_from_text(text)

    assert "Introduction" in section or "1." in section


def test_extract_section_title():
    """Test section extraction from title case heading."""
    text = "Policy Exclusions\n\nThe following are excluded..."
    section = extract_section_from_text(text)

    assert "Exclusions" in section or "Policy" in section


def test_extract_section_fallback():
    """Test fallback section extraction."""
    text = "this is just regular text without a clear heading"
    section = extract_section_from_text(text)

    # Should return first few words
    assert len(section) > 0
    assert "this is just" in section.lower()
