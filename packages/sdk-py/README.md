# UltraBase Python SDK

Async Python client for the UltraBase API.

## Installation

```bash
pip install ultrabase
```

## Usage

```python
import asyncio
from ultrabase import UltraBase

async def main():
    async with UltraBase("http://localhost:8001", token="your-jwt") as ub:
        # List projects
        projects = await ub.projects.list()
        project_id = projects[0].id

        # Upload a document to RAG
        await ub.rag.create_source(
            project_id=project_id,
            name="My Document",
            content="This is the content of my document.",
            type="text",
        )

        # Search the knowledge base
        results = await ub.rag.search(project_id, "What is UltraBase?")
        for r in results:
            print(f"[{r.source_name}] {r.content[:100]}...")

        # Create an agent
        agent = await ub.agents.create(
            project_id=project_id,
            name="Q&A Agent",
            system_prompt="Answer questions using the knowledge base.",
            tools=["knowledge_base_search"],
        )

        # Chat with the agent
        session = await ub.agents.create_session(agent.id)
        async for event in ub.agents.run(agent.id, session.id, "What is UltraBase?"):
            print(event)

asyncio.run(main())
```
