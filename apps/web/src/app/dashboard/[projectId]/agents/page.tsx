"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface Agent {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  system_prompt: string;
  model: string;
  tools: string[];
  created_at: string;
}

export default function AgentsPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [systemPrompt, setSystemPrompt] = useState(
    "You are a helpful assistant. Use the knowledge_base_search tool to find relevant information from the project's documents before answering."
  );
  const [model, setModel] = useState("gpt-4o-mini");
  const [tools, setTools] = useState("knowledge_base_search, calculator");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const supabase = createClient();

  const fetchAgents = useCallback(async (pid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch(`/api/agents?project_id=${pid}`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (res.ok) setAgents(await res.json());
    setLoading(false);
  }, []);

  useEffect(() => {
    params.then(({ projectId: pid }) => {
      setProjectId(pid);
      fetchAgents(pid);
    });
  }, [params, fetchAgents]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const toolList = tools
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    const res = await fetch("/api/agents", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({
        project_id: projectId,
        name,
        description: description || null,
        system_prompt: systemPrompt,
        model,
        tools: toolList,
      }),
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Failed to create agent");
    } else {
      setShowCreate(false);
      setName("");
      setDescription("");
      setSystemPrompt("You are a helpful assistant.");
      fetchAgents(projectId);
    }
    setCreating(false);
  };

  const handleDelete = async (agentId: string) => {
    if (!confirm("Delete this agent and all its sessions?")) return;

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    await fetch(`/api/agents/${agentId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    fetchAgents(projectId);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
            Agents
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Create AI agents with tools and knowledge bases
          </p>
        </div>
        <div className="flex gap-2">
          <Link href={`/dashboard/${projectId}`}>
            <Button variant="outline" size="sm">
              ← Back
            </Button>
          </Link>
          <Button onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? "Cancel" : "New Agent"}
          </Button>
        </div>
      </div>

      {showCreate && (
        <div className="mb-6 rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Create Agent
          </h2>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  placeholder="Document Q&A Agent"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="model">Model</Label>
                <Input
                  id="model"
                  placeholder="gpt-4o-mini"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                />
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                placeholder="Answers questions about project documents"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="systemPrompt">System Prompt</Label>
              <textarea
                id="systemPrompt"
                className="w-full rounded-md border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-800 dark:bg-zinc-950 min-h-[100px]"
                value={systemPrompt}
                onChange={(e) => setSystemPrompt(e.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="tools">
                Tools (comma-separated)
              </Label>
              <Input
                id="tools"
                placeholder="knowledge_base_search, calculator"
                value={tools}
                onChange={(e) => setTools(e.target.value)}
              />
              <p className="text-xs text-zinc-500">
                Available: knowledge_base_search, calculator
              </p>
            </div>
            {error && (
              <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
            )}
            <Button type="submit" disabled={creating}>
              {creating ? "Creating..." : "Create Agent"}
            </Button>
          </form>
        </div>
      )}

      {loading ? (
        <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>
      ) : agents.length === 0 ? (
        <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-600 dark:text-zinc-400">
            No agents yet. Create your first agent to get started.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {agents.map((agent) => (
            <div
              key={agent.id}
              className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex-1">
                <div className="flex items-center gap-3">
                  <h3 className="font-medium text-black dark:text-zinc-50">
                    {agent.name}
                  </h3>
                  <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                    {agent.model}
                  </span>
                </div>
                {agent.description && (
                  <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                    {agent.description}
                  </p>
                )}
                {agent.tools.length > 0 && (
                  <div className="mt-2 flex gap-1">
                    {agent.tools.map((tool) => (
                      <span
                        key={tool}
                        className="rounded bg-blue-50 px-2 py-0.5 text-xs text-blue-700 dark:bg-blue-900/30 dark:text-blue-300"
                      >
                        {tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Link href={`/dashboard/${projectId}/agents/${agent.id}`}>
                  <Button variant="outline" size="sm">
                    Chat
                  </Button>
                </Link>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleDelete(agent.id)}
                >
                  Delete
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
