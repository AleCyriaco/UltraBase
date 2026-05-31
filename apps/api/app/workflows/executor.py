"""DAG workflow executor — topological sort + node dispatch."""

import json
import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


@dataclass
class WorkflowEvent:
    """Event emitted during workflow execution."""

    type: str  # node_start, node_complete, node_error, workflow_complete, workflow_error
    data: dict = field(default_factory=dict)


@dataclass
class NodeResult:
    """Result of executing a single node."""

    node_id: str
    status: str  # completed, error, skipped
    output: dict = field(default_factory=dict)
    error: str | None = None


# =============================================================================
# Topological sort
# =============================================================================


def topological_sort(nodes: list[dict], edges: list[dict]) -> list[str]:
    """Sort nodes in topological order based on edges.

    Returns a list of node IDs in execution order.
    Raises ValueError if there's a cycle.
    """
    # Build adjacency list and in-degree map
    graph: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {n["id"]: 0 for n in nodes}

    for edge in edges:
        src = edge.get("source", edge.get("from"))
        tgt = edge.get("target", edge.get("to"))
        if src in in_degree and tgt in in_degree:
            graph[src].append(tgt)
            in_degree[tgt] = in_degree.get(tgt, 0) + 1

    # Kahn's algorithm
    queue: deque[str] = deque()
    for node_id, deg in in_degree.items():
        if deg == 0:
            queue.append(node_id)

    sorted_ids: list[str] = []
    while queue:
        node_id = queue.popleft()
        sorted_ids.append(node_id)
        for neighbor in graph[node_id]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if len(sorted_ids) != len(nodes):
        raise ValueError("Workflow graph contains a cycle")

    return sorted_ids


def get_node_by_id(nodes: list[dict], node_id: str) -> dict | None:
    """Find a node by its ID."""
    for node in nodes:
        if node["id"] == node_id:
            return node
    return None


# =============================================================================
# Node executors
# =============================================================================


async def execute_trigger_node(node: dict, input_data: dict) -> dict:
    """Execute a trigger node — passes input through."""
    return {"triggered": True, "input": input_data}


async def execute_condition_node(node: dict, context: dict) -> dict:
    """Execute a condition node — evaluates an expression.

    The node's config should have a 'condition' field with a Python expression.
    The expression can reference 'input' (the workflow input) and 'results'
    (outputs of previous nodes).
    """
    config = node.get("data", {}).get("config", {})
    condition = config.get("condition", "True")

    try:
        # Evaluate with restricted globals
        result = eval(
            condition,
            {"__builtins__": {}},
            {  # noqa: S307
                "input": context.get("input", {}),
                "results": context.get("results", {}),
                "True": True,
                "False": False,
                "None": None,
            },
        )
        return {"condition_result": bool(result), "expression": condition}
    except Exception as e:
        return {"condition_result": False, "expression": condition, "error": str(e)}


async def execute_agent_node(
    node: dict, context: dict, session: AsyncSession, project_id: str
) -> dict:
    """Execute an agent node — runs an agent with a message.

    Config: agent_id, message_template (can reference {input} and {results})
    """
    from app.agents.react import run_agent

    config = node.get("data", {}).get("config", {})
    agent_id = config.get("agent_id")
    message_template = config.get("message", "Process this: {input}")

    if not agent_id:
        return {"error": "No agent_id configured"}

    # Format message with context
    try:
        message = message_template.format(
            input=json.dumps(context.get("input", {})),
            results=json.dumps(context.get("results", {})),
        )
    except (KeyError, ValueError):
        message = message_template

    # Get agent definition
    result = await session.execute(
        text(
            """SELECT id, system_prompt, model, config
            FROM public.agent_definitions WHERE id = :id"""
        ),
        {"id": str(agent_id)},
    )
    agent = result.first()
    if not agent:
        return {"error": f"Agent {agent_id} not found"}

    agent_config = agent.config or {}
    if isinstance(agent_config, str):
        agent_config = json.loads(agent_config)
    tool_names = agent_config.get("tools", [])

    # Create a temporary session
    session_result = await session.execute(
        text(
            """INSERT INTO public.agent_sessions (agent_id, project_id, title)
            VALUES (:agent_id, :project_id, 'Workflow execution')
            RETURNING id"""
        ),
        {"agent_id": str(agent_id), "project_id": project_id},
    )
    agent_session_id = str(session_result.first().id)
    await session.commit()

    # Run the agent
    final_output = ""
    async for event in run_agent(
        session=session,
        agent_id=str(agent.id),
        session_id=agent_session_id,
        project_id=project_id,
        user_message=message,
        system_prompt=agent.system_prompt,
        model=agent.model,
        tool_names=tool_names,
    ):
        if event.type == "done":
            final_output = event.data.get("content", "")
        elif event.type == "error":
            return {"error": event.data.get("error", "Agent error")}

    return {"output": final_output, "agent_session_id": agent_session_id}


async def execute_http_node(node: dict, context: dict) -> dict:
    """Execute an HTTP node — makes an HTTP request.

    Config: method, url, headers, body_template
    """
    config = node.get("data", {}).get("config", {})
    method = config.get("method", "GET").upper()
    url = config.get("url", "")
    headers = config.get("headers", {})
    body_template = config.get("body", None)

    # Format URL and body with context
    try:
        url = url.format(
            input=json.dumps(context.get("input", {})),
            results=json.dumps(context.get("results", {})),
        )
    except (KeyError, ValueError):
        pass

    body = None
    if body_template:
        try:
            body_str = body_template.format(
                input=json.dumps(context.get("input", {})),
                results=json.dumps(context.get("results", {})),
            )
            body = json.loads(body_str)
        except (KeyError, ValueError, json.JSONDecodeError):
            body = body_template

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(method=method, url=url, headers=headers, json=body)
            try:
                response_body = response.json()
            except Exception:
                response_body = response.text

            return {
                "status_code": response.status_code,
                "body": response_body,
                "url": url,
                "method": method,
            }
    except Exception as e:
        return {"error": str(e), "url": url, "method": method}


async def execute_code_node(node: dict, context: dict) -> dict:
    """Execute a code node — runs Python code.

    Config: code (Python code string)
    The code can access 'input' and 'results' from context.
    Must set 'output' variable for the result.
    """
    config = node.get("data", {}).get("config", {})
    code = config.get("code", "output = {}")

    # Build execution environment
    exec_globals = {
        "__builtins__": {
            "print": print,
            "len": len,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "dict": dict,
            "list": list,
            "tuple": tuple,
            "set": set,
            "range": range,
            "enumerate": enumerate,
            "zip": zip,
            "map": map,
            "filter": filter,
            "sorted": sorted,
            "reversed": reversed,
            "min": min,
            "max": max,
            "sum": sum,
            "abs": abs,
            "round": round,
            "isinstance": isinstance,
            "type": type,
            "hasattr": hasattr,
            "getattr": getattr,
            "json": json,
        }
    }
    exec_locals = {
        "input": context.get("input", {}),
        "results": context.get("results", {}),
        "output": {},
    }

    try:
        exec(code, exec_globals, exec_locals)  # noqa: S102
        return {"output": exec_locals.get("output", {})}
    except Exception as e:
        return {"error": str(e), "code": code}


# =============================================================================
# Main executor
# =============================================================================


async def execute_workflow(
    session: AsyncSession,
    workflow_id: str,
    project_id: str,
    graph: dict,
    input_data: dict,
) -> AsyncGenerator[WorkflowEvent, None]:
    """Execute a workflow DAG.

    Yields WorkflowEvent objects as nodes execute.
    """
    run_id = str(uuid.uuid4())
    start_time = time.time()

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    # Create run record
    await session.execute(
        text(
            """INSERT INTO public.workflow_runs
            (id, workflow_id, project_id, status, input, started_at)
            VALUES (:id, :workflow_id, :project_id, 'running', :input, now())"""
        ),
        {
            "id": run_id,
            "workflow_id": workflow_id,
            "project_id": project_id,
            "input": json.dumps(input_data),
        },
    )
    await session.commit()

    try:
        # Topological sort
        execution_order = topological_sort(nodes, edges)
    except ValueError as e:
        await session.execute(
            text(
                """UPDATE public.workflow_runs
                SET status = 'error', error_message = :error, completed_at = now()
                WHERE id = :id"""
            ),
            {"id": run_id, "error": str(e)},
        )
        await session.commit()
        yield WorkflowEvent(type="workflow_error", data={"run_id": run_id, "error": str(e)})
        return

    # Execution context — accumulates results from each node
    context: dict = {"input": input_data, "results": {}}

    try:
        for node_id in execution_order:
            node = get_node_by_id(nodes, node_id)
            if not node:
                continue

            node_type = node.get("type", node.get("data", {}).get("type", "unknown"))
            node_label = node.get("data", {}).get("label", node_type)

            # Create node run record
            node_run_id = str(uuid.uuid4())
            await session.execute(
                text(
                    """INSERT INTO public.workflow_node_runs
                    (id, run_id, node_id, project_id, status, input, started_at)
                    VALUES (:id, :run_id, :node_id, :project_id, 'running', :input, now())"""
                ),
                {
                    "id": node_run_id,
                    "run_id": run_id,
                    "node_id": node_id,
                    "project_id": project_id,
                    "input": json.dumps(context),
                },
            )
            await session.commit()

            yield WorkflowEvent(
                type="node_start",
                data={
                    "run_id": run_id,
                    "node_id": node_id,
                    "node_type": node_type,
                    "label": node_label,
                },
            )

            # Execute based on node type
            node_result: dict
            if node_type == "trigger":
                node_result = await execute_trigger_node(node, input_data)
            elif node_type == "condition":
                node_result = await execute_condition_node(node, context)
                # If condition is false, skip downstream nodes
                if not node_result.get("condition_result", True):
                    await session.execute(
                        text(
                            """UPDATE public.workflow_node_runs
                            SET status = 'skipped', output = :output, completed_at = now()
                            WHERE id = :id"""
                        ),
                        {"id": node_run_id, "output": json.dumps(node_result)},
                    )
                    await session.commit()
                    yield WorkflowEvent(
                        type="node_skip",
                        data={"run_id": run_id, "node_id": node_id, "reason": "condition_false"},
                    )
                    continue
            elif node_type == "agent":
                node_result = await execute_agent_node(node, context, session, project_id)
            elif node_type == "http":
                node_result = await execute_http_node(node, context)
            elif node_type == "code":
                node_result = await execute_code_node(node, context)
            else:
                node_result = {"error": f"Unknown node type: {node_type}"}

            # Check for errors
            is_error = "error" in node_result
            status = "error" if is_error else "completed"

            # Update node run
            await session.execute(
                text(
                    """UPDATE public.workflow_node_runs
                    SET status = :status, output = :output,
                        error_message = :error, completed_at = now()
                    WHERE id = :id"""
                ),
                {
                    "id": node_run_id,
                    "status": status,
                    "output": json.dumps(node_result),
                    "error": node_result.get("error"),
                },
            )
            await session.commit()

            # Store result in context
            context["results"][node_id] = node_result

            if is_error:
                yield WorkflowEvent(
                    type="node_error",
                    data={"run_id": run_id, "node_id": node_id, "error": node_result["error"]},
                )
                # Stop execution on error
                raise Exception(f"Node {node_label} failed: {node_result['error']}")

            yield WorkflowEvent(
                type="node_complete",
                data={"run_id": run_id, "node_id": node_id, "output": node_result},
            )

        # Workflow complete
        duration = time.time() - start_time
        final_output = context["results"]

        await session.execute(
            text(
                """UPDATE public.workflow_runs
                SET status = 'completed', output = :output, completed_at = now(),
                    metadata = :metadata
                WHERE id = :id"""
            ),
            {
                "id": run_id,
                "output": json.dumps(final_output),
                "metadata": json.dumps(
                    {
                        "duration_seconds": round(duration, 2),
                        "nodes_executed": len(execution_order),
                    }
                ),
            },
        )
        await session.commit()

        yield WorkflowEvent(
            type="workflow_complete",
            data={"run_id": run_id, "output": final_output, "duration_seconds": round(duration, 2)},
        )

    except Exception as e:
        logger.exception("Workflow execution failed")
        duration = time.time() - start_time

        await session.execute(
            text(
                """UPDATE public.workflow_runs
                SET status = 'error', error_message = :error, completed_at = now(),
                    metadata = :metadata
                WHERE id = :id"""
            ),
            {
                "id": run_id,
                "error": str(e),
                "metadata": json.dumps({"duration_seconds": round(duration, 2)}),
            },
        )
        await session.commit()

        yield WorkflowEvent(
            type="workflow_error",
            data={"run_id": run_id, "error": str(e)},
        )
