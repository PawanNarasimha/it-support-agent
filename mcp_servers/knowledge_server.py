
import re
from pathlib import Path
from mcp.server import MCPServer

mcp = MCPServer("ITKnowledgeServer")

KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[1] / "knowledge_base"
)


@mcp.tool()
def get_knowledge_article(article_id: str) -> str:
    """Read an IT knowledge article by ID, such as KB-001."""

    article_id = article_id.strip().upper()

    if not re.fullmatch(r"KB-\d{3}", article_id):
        return "Invalid article ID."

    file_path = KNOWLEDGE_DIR / f"{article_id}.md"

    if not file_path.is_file():
        return f"Article {article_id} not found."

    return file_path.read_text(encoding="utf-8")[:3000]


if __name__ == "__main__":
    mcp.run()
