"""Tool system for agents — registry, built-in tools, and execution."""

import logging
import math
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.search import hybrid_search

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """Result of a tool execution."""

    name: str
    output: str
    metadata: dict


# =============================================================================
# Tool definitions (OpenAI function-calling format)
# =============================================================================

KNOWLEDGE_BASE_SEARCH: dict = {
    "name": "knowledge_base_search",
    "description": (
        "Search the project's knowledge base for relevant document chunks. "
        "Returns cited passages from uploaded documents. Use this when the "
        "user asks a question that might be answered by the project's documents."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query to find relevant document chunks.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of results to return (default 5).",
                "default": 5,
            },
        },
        "required": ["query"],
    },
}

CALCULATOR: dict = {
    "name": "calculator",
    "description": (
        "Evaluate a mathematical expression. Supports basic arithmetic, "
        "powers, roots, and common math functions (sin, cos, tan, log, sqrt, etc)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": (
                    "The mathematical expression to evaluate, e.g. '2 + 3 * 4' or 'sqrt(144)'."
                ),
            },
        },
        "required": ["expression"],
    },
}

# Built-in tool registry
BUILTIN_TOOLS: dict[str, dict] = {
    "knowledge_base_search": KNOWLEDGE_BASE_SEARCH,
    "calculator": CALCULATOR,
}


def get_tools(tool_names: list[str]) -> list[dict]:
    """Get tool definitions for the given tool names."""
    tools = []
    for name in tool_names:
        if name in BUILTIN_TOOLS:
            tools.append(BUILTIN_TOOLS[name])
        else:
            logger.warning(f"Unknown tool: {name}")
    return tools


# =============================================================================
# Tool execution
# =============================================================================

# Safe math functions for calculator
_SAFE_MATH_NAMES = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "pow": pow,
    "int": int,
    "float": float,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "exp": math.exp,
    "ceil": math.ceil,
    "floor": math.floor,
    "pi": math.pi,
    "e": math.e,
}


async def execute_tool(
    name: str,
    arguments: dict,
    session: AsyncSession,
    project_id: str,
) -> ToolResult:
    """Execute a tool by name.

    Args:
        name: Tool name
        arguments: Tool arguments
        session: Database session (for knowledge_base_search)
        project_id: Project ID (for knowledge_base_search)

    Returns:
        ToolResult with the tool's output
    """
    if name == "knowledge_base_search":
        return await _execute_knowledge_base_search(arguments, session, project_id)
    elif name == "calculator":
        return _execute_calculator(arguments)
    else:
        return ToolResult(
            name=name,
            output=f"Error: Unknown tool '{name}'",
            metadata={},
        )


async def _execute_knowledge_base_search(
    arguments: dict,
    session: AsyncSession,
    project_id: str,
) -> ToolResult:
    """Search the knowledge base."""
    query = arguments.get("query", "")
    limit = arguments.get("limit", 5)

    if not query:
        return ToolResult(
            name="knowledge_base_search",
            output="Error: No query provided",
            metadata={},
        )

    try:
        results = await hybrid_search(
            session=session,
            project_id=project_id,
            query=query,
            limit=limit,
        )

        if not results:
            return ToolResult(
                name="knowledge_base_search",
                output="No relevant documents found.",
                metadata={"query": query, "result_count": 0},
            )

        # Format results with citations
        parts = []
        for i, r in enumerate(results, 1):
            sim = f" (similarity: {r.similarity:.1%})" if r.similarity else ""
            header = f"[{i}] Source: {r.source_name} (chunk {r.chunk_index + 1}){sim}"
            parts.append(f"{header}\n{r.content}")

        return ToolResult(
            name="knowledge_base_search",
            output="\n\n".join(parts),
            metadata={
                "query": query,
                "result_count": len(results),
                "sources": list({r.source_name for r in results}),
            },
        )
    except Exception as e:
        logger.exception("Knowledge base search failed")
        return ToolResult(
            name="knowledge_base_search",
            output=f"Error searching knowledge base: {e}",
            metadata={"query": query, "error": str(e)},
        )


def _execute_calculator(arguments: dict) -> ToolResult:
    """Evaluate a math expression safely."""
    expression = arguments.get("expression", "")

    if not expression:
        return ToolResult(
            name="calculator",
            output="Error: No expression provided",
            metadata={},
        )

    try:
        # Evaluate with restricted globals for safety
        result = eval(expression, {"__builtins__": {}}, _SAFE_MATH_NAMES)  # noqa: S307
        return ToolResult(
            name="calculator",
            output=str(result),
            metadata={"expression": expression, "result": result},
        )
    except Exception as e:
        return ToolResult(
            name="calculator",
            output=f"Error evaluating expression: {e}",
            metadata={"expression": expression, "error": str(e)},
        )
