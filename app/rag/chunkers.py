"""Text chunking utilities for document ingestion."""

import re
from typing import Iterator


class SimpleTextChunker:
    """Simple text splitter with overlap."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 200):
        """
        Initialize chunker.
        
        Args:
            chunk_size: Target size of each chunk in characters
            chunk_overlap: Number of characters to overlap between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str, section: str = "") -> Iterator[dict[str, str]]:
        """
        Split text into overlapping chunks.
        
        Args:
            text: Input text to chunk
            section: Optional section identifier for the text
            
        Yields:
            Dictionaries with 'text' and 'section' keys
        """
        # Clean and normalize text
        text = self._clean_text(text)

        # Split into paragraphs first (preserve structure)
        paragraphs = re.split(r"\n\s*\n", text)

        current_chunk = ""
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # If paragraph alone exceeds chunk size, split it
            if len(para) > self.chunk_size:
                # Yield any accumulated chunk first
                if current_chunk:
                    yield {"text": current_chunk.strip(), "section": section}
                    # Keep overlap
                    current_chunk = current_chunk[-self.chunk_overlap :]

                # Split long paragraph by sentences
                for sentence_chunk in self._split_long_paragraph(para):
                    yield {"text": sentence_chunk, "section": section}

                current_chunk = ""
                continue

            # Check if adding this paragraph would exceed chunk size
            if len(current_chunk) + len(para) + 2 > self.chunk_size:
                # Yield current chunk
                if current_chunk:
                    yield {"text": current_chunk.strip(), "section": section}
                    # Keep overlap from end of chunk
                    overlap_text = current_chunk[-self.chunk_overlap :]
                    current_chunk = overlap_text + "\n\n" + para
                else:
                    current_chunk = para
            else:
                # Add paragraph to current chunk
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para

        # Yield final chunk
        if current_chunk.strip():
            yield {"text": current_chunk.strip(), "section": section}

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        # Remove excessive whitespace
        text = re.sub(r" +", " ", text)
        # Normalize line breaks
        text = re.sub(r"\n\n+", "\n\n", text)
        return text.strip()

    def _split_long_paragraph(self, para: str) -> Iterator[str]:
        """Split a long paragraph into sentence-based chunks."""
        # Simple sentence splitter
        sentences = re.split(r"(?<=[.!?])\s+", para)

        current_chunk = ""
        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 > self.chunk_size:
                if current_chunk:
                    yield current_chunk.strip()
                    # Keep overlap
                    words = current_chunk.split()
                    overlap_words = words[-30:] if len(words) > 30 else words
                    current_chunk = " ".join(overlap_words) + " " + sentence
                else:
                    # Single sentence too long, split by words
                    yield sentence[: self.chunk_size]
                    current_chunk = sentence[self.chunk_size - self.chunk_overlap :]
            else:
                if current_chunk:
                    current_chunk += " " + sentence
                else:
                    current_chunk = sentence

        if current_chunk.strip():
            yield current_chunk.strip()


def extract_section_from_text(text: str) -> str:
    """
    Attempt to extract section/heading from text.
    
    Simple heuristic: look for lines that start with numbers, bullets, or are short.
    """
    lines = text.split("\n")
    for line in lines[:3]:  # Check first few lines
        line = line.strip()
        # Check if it looks like a heading
        if line and (
            re.match(r"^\d+\.?\s+[A-Z]", line)  # Numbered section
            or re.match(r"^[A-Z][A-Za-z\s]{3,30}$", line)  # Title case short line
            or line.startswith("#")  # Markdown heading
        ):
            return line.lstrip("#").strip()

    # Default: use first few words
    words = text.split()[:5]
    return " ".join(words) + "..." if len(words) == 5 else " ".join(words)
