# UltraBase TypeScript SDK

TypeScript client for the UltraBase API.

## Installation

```bash
npm install ultrabase
```

## Usage

```typescript
import { UltraBase } from "ultrabase";

const ub = new UltraBase("http://localhost:8001", "your-jwt");

// List projects
const projects = await ub.projects.list();
const projectId = projects[0].id;

// Upload a document to RAG
await ub.rag.createSource(projectId, "My Document", "Content here...");

// Search the knowledge base
const results = await ub.rag.search(projectId, "What is UltraBase?");
for (const r of results) {
  console.log(`[${r.source_name}] ${r.content.slice(0, 100)}...`);
}

// Create an agent and chat
const agent = await ub.agents.create(projectId, "Q&A Agent", {
  systemPrompt: "Answer using the knowledge base.",
  tools: ["knowledge_base_search"],
});

const session = await ub.agents.createSession(agent.id);
for await (const event of ub.agents.run(agent.id, session.id, "What is UltraBase?")) {
  console.log(event);
}
```
