"""MarkItDown plugin that converts HTML with ChromeRAG: main content only, as Markdown."""

from markitdown_chromerag._plugin import (
    PRIORITY,
    ChromeRAGHtmlConverter,
    __plugin_interface_version__,
    register_converters,
)

__version__ = "0.1.0"

__all__ = [
    "__plugin_interface_version__",
    "register_converters",
    "ChromeRAGHtmlConverter",
    "PRIORITY",
]
