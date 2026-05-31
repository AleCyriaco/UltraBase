"""ReAct agent loop — think, act, observe, repeat."""

import json
import logging
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import ChatResponse, chat_completion
from app.agents.tools import execute_tool, get_tools

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 10


@dataclass
class AgentEvent:
    """An event emitted during agent execution."""

    type: str  # thinking, tool_call, tool_result, message, error, done
    data: dict = field(default_factory=dict)


async def run_agent(
    session: AsyncSession,
    agent_id: str,
    session_id: str,
    project_id: str,
    user_message: str,
    system_prompt: str,
    model: str,
    tool_names: list[str],
    history: list[dict] | None = None,
) -> AsyncGenerator[AgentEvent, None]:
    """Run the ReAct agent loop.

    Yields AgentEvent objects as the agent thinks, calls tools, and responds.

    Args:
        session: Database session
        agent_id: Agent definition ID
        session_id: Agent session ID
        project_id: Project ID
        user_message: The user's message
        system_prompt: The agent's system prompt
        model: LLM model to use
        tool_names: List of tool names the agent can use
        history: Previous messages in the conversation
    """
    import uuid

    run_id = str(uuid.uuid4())
    start_time = time.time()

    # Create run record
    await session.execute(
        text(
            """
            INSERT INTO public.agent_runs
                (id, agent_id, session_id, project_id, status, input, started_at)
            VALUES (:id, :agent_id, :session_id, :project_id, 'running', :input, now())
            """
        ),
        {
            "id": run_id,
            "agent_id": agent_id,
            "session_id": session_id,
            "project_id": project_id,
            "input": user_message,
        },
    )
    await session.commit()

    # Build message list
    messages: list[dict] = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    # Save user message
    await _save_message(session, session_id, project_id, "user", user_message)

    # Get tool definitions
    tools = get_tools(tool_names) if tool_names else None

    total_tokens = 0
    tool_call_count = 0

    try:
        for iteration in range(MAX_ITERATIONS):
            yield AgentEvent(type="thinking", data={"iteration": iteration + 1})

            # Call LLM
            response: ChatResponse = await chat_completion(
                messages=messages,
                model=model,
                tools=tools,
            )

            # Track tokens
            usage = response.usage or {}
            total_tokens += usage.get("total_tokens", 0)

            yield AgentEvent(
                type="llm_response",
                data={
                    "content": response.message.content,
                    "tool_calls": [
                        {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                        for tc in response.message.tool_calls
                    ],
                    "finish_reason": response.finish_reason,
                    "tokens": usage,
                },
            )

            # If no tool calls, we're done
            if not response.message.tool_calls:
                final_content = response.message.content or ""

                # Save assistant message
                await _save_message(
                    session,
                    session_id,
                    project_id,
                    "assistant",
                    final_content,
                    metadata={"tokens": usage, "iterations": iteration + 1},
                )

                # Update run
                duration = time.time() - start_time
                await session.execute(
                    text(
                        """
                        UPDATE public.agent_runs
                        SET status = 'completed', output = :output,
                            completed_at = now(),
                            metadata = :metadata
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": run_id,
                        "output": final_content,
                        "metadata": json.dumps(
                            {
                                "total_tokens": total_tokens,
                                "tool_call_count": tool_call_count,
                                "iterations": iteration + 1,
                                "duration_seconds": round(duration, 2),
                            }
                        ),
                    },
                )
                await session.commit()

                yield AgentEvent(
                    type="done",
                    data={
                        "run_id": run_id,
                        "content": final_content,
                        "total_tokens": total_tokens,
                        "tool_call_count": tool_call_count,
                        "iterations": iteration + 1,
                        "duration_seconds": round(duration, 2),
                    },
                )
                return

            # Process tool calls
            # Add assistant message with tool calls to history
            assistant_msg: dict = {
                "role": "assistant",
                "content": response.message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                    for tc in response.message.tool_calls
                ],
            }
            messages.append(assistant_msg)

            # Execute each tool call
            for tc in response.message.tool_calls:
                tool_call_count += 1

                yield AgentEvent(
                    type="tool_call",
                    data={"id": tc.id, "name": tc.name, "arguments": tc.arguments},
                )

                result = await execute_tool(
                    name=tc.name,
                    arguments=tc.arguments,
                    session=session,
                    project_id=project_id,
                )

                # Save tool call message
                await _save_message(
                    session,
                    session_id,
                    project_id,
                    "tool",
                    result.output,
                    metadata={
                        "tool_name": tc.name,
                        "tool_arguments": tc.arguments,
                        "tool_metadata": result.metadata,
                    },
                )

                yield AgentEvent(
                    type="tool_result",
                    data={
                        "id": tc.id,
                        "name": tc.name,
                        "output": result.output,
                        "metadata": result.metadata,
                    },
                )

                # Add tool result to messages
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result.output,
                    }
                )

        # Max iterations reached
        final_content = (
            "I reached the maximum number of thinking steps. Here's what I found so far."
        )
        await _save_message(
            session,
            session_id,
            project_id,
            "assistant",
            final_content,
            metadata={"error": "max_iterations_reached"},
        )

        duration = time.time() - start_time
        await session.execute(
            text(
                """
                UPDATE public.agent_runs
                SET status = 'error', error_message = 'Max iterations reached',
                    output = :output, completed_at = now(),
                    metadata = :metadata
                WHERE id = :id
                """
            ),
            {
                "id": run_id,
                "output": final_content,
                "metadata": json.dumps(
                    {
                        "total_tokens": total_tokens,
                        "tool_call_count": tool_call_count,
                        "iterations": MAX_ITERATIONS,
                        "duration_seconds": round(duration, 2),
                    }
                ),
            },
        )
        await session.commit()

        yield AgentEvent(
            type="done",
            data={
                "run_id": run_id,
                "content": final_content,
                "error": "max_iterations_reached",
            },
        )

    except Exception as e:
        logger.exception("Agent run failed")
        duration = time.time() - start_time

        await session.execute(
            text(
                """
                UPDATE public.agent_runs
                SET status = 'error', error_message = :error,
                    completed_at = now(),
                    metadata = :metadata
                WHERE id = :id
                """
            ),
            {
                "id": run_id,
                "error": str(e),
                "metadata": json.dumps(
                    {
                        "total_tokens": total_tokens,
                        "tool_call_count": tool_call_count,
                        "duration_seconds": round(duration, 2),
                    }
                ),
            },
        )
        await session.commit()

        yield AgentEvent(
            type="error",
            data={"run_id": run_id, "error": str(e)},
        )


async def _save_message(
    session: AsyncSession,
    session_id: str,
    project_id: str,
    role: str,
    content: str,
    metadata: dict | None = None,
):
    """Save a message to the database."""
    await session.execute(
        text(
            """
            INSERT INTO public.agent_messages
                (session_id, project_id, role, content, metadata)
            VALUES (:session_id, :project_id, :role, :content, :metadata)
            """
        ),
        {
            "session_id": session_id,
            "project_id": project_id,
            "role": role,
            "content": content,
            "metadata": json.dumps(metadata or {}),
        },
    )
    await session.commit()
