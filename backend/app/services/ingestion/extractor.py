import logging
from pathlib import Path

import fitz  # PyMuPDF

logger = logging.getLogger("aiops")


class TextExtractor:
    """Extracts raw text from supported file formats (PDF, TXT)."""

    @staticmethod
    def extract(file_path: str) -> str:
        """Extract text from a file based on its extension.

        Args:
            file_path: Absolute path to the file on disk.

        Returns:
            Extracted text content as a single string.

        Raises:
            ValueError: If the file format is unsupported.
            FileNotFoundError: If the file does not exist.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()

        if suffix == ".pdf":
            return TextExtractor._extract_pdf(file_path)
        elif suffix in (".txt", ".md"):
            return TextExtractor._extract_txt(file_path)
        elif suffix == ".json":
            return TextExtractor._extract_json(file_path)
        elif suffix == ".docx":
            return TextExtractor._extract_docx(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    @staticmethod
    def _extract_pdf(file_path: str) -> str:
        """Extract text from a PDF file using PyMuPDF."""
        text_parts: list[str] = []
        try:
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                page_text = page.get_text("text")
                if page_text.strip():
                    text_parts.append(page_text)
            doc.close()
        except Exception as exc:
            logger.error(f"Failed to extract PDF text from {file_path}: {exc}")
            raise

        full_text = "\n\n".join(text_parts)
        logger.info(f"Extracted {len(full_text)} chars from PDF: {file_path}")
        return full_text

    @staticmethod
    def _extract_txt(file_path: str) -> str:
        """Extract text from a plain text file."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception as exc:
            logger.error(f"Failed to read TXT file {file_path}: {exc}")
            raise

        logger.info(f"Read {len(content)} chars from TXT/MD: {file_path}")
        return content

    @staticmethod
    def _extract_json(file_path: str) -> str:
        """Extract text from a JSON file (e.g., simulated Slack/Notion data)."""
        import json
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Simple heuristic: dump as formatted string, or extract text fields
            # For RAG, a formatted JSON string is often acceptable, but flattening is better.
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                # Simulated slack/notion messages or general list of objects
                lines = []
                for item in data:
                    # Look for common user fields
                    user = item.get("user", item.get("author", item.get("sender", "Unknown")))
                    
                    # Look for common text content fields
                    text = item.get("text", item.get("content", item.get("message", item.get("body", ""))))
                    
                    if text:
                        lines.append(f"{user}: {text}")
                content = "\n".join(lines)
            else:
                content = json.dumps(data, indent=2)
                
        except Exception as exc:
            logger.error(f"Failed to extract JSON text from {file_path}: {exc}")
            raise

        logger.info(f"Extracted {len(content)} chars from JSON: {file_path}")
        return content

    @staticmethod
    def _extract_docx(file_path: str) -> str:
        """Extract text from a Word document using python-docx."""
        from docx import Document as WordDoc
        try:
            doc = WordDoc(file_path)
            full_text = []
            for para in doc.paragraphs:
                full_text.append(para.text)
            content = "\n".join(full_text)
        except Exception as exc:
            logger.error(f"Failed to extract DOCX text from {file_path}: {exc}")
            raise

        logger.info(f"Extracted {len(content)} chars from DOCX: {file_path}")
        return content
