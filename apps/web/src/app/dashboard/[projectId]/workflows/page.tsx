"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface Workflow {
  id: string;
  name: string;
  description: string | null;
  graph: { nodes: unknown[]; edges: unknown[] };
  slug: string | null;
  is_deployed: boolean;
  created_at: string;
}

export default function WorkflowsPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const supabase = createClient();

  const fetchWorkflows = useCallback(async (pid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch(`/api/workflows?project_id=${pid}`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (res.ok) setWorkflows(await res.json());
    setLoading(false);
  }, []);

  useEffect(() => {
    params.then(({ projectId: pid }) => {
      setProjectId(pid);
      fetchWorkflows(pid);
    });
  }, [params, fetchWorkflows]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const defaultGraph = {
      nodes: [
        {
          id: "trigger_1",
          type: "trigger",
          position: { x: 250, y: 50 },
          data: { label: "Start", config: {} },
        },
      ],
      edges: [],
    };

    const res = await fetch("/api/workflows", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({
        project_id: projectId,
        name,
        description: description || null,
        graph: defaultGraph,
      }),
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Failed to create workflow");
    } else {
      setShowCreate(false);
      setName("");
      setDescription("");
      fetchWorkflows(projectId);
    }
    setCreating(false);
  };

  const handleDelete = async (workflowId: string) => {
    if (!confirm("Delete this workflow?")) return;

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    await fetch(`/api/workflows/${workflowId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    fetchWorkflows(projectId);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
            Workflows
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Build visual workflows with triggers, conditions, agents, and more
          </p>
        </div>
        <div className="flex gap-2">
          <Link href={`/dashboard/${projectId}`}>
            <Button variant="outline" size="sm">
              ← Back
            </Button>
          </Link>
          <Button onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? "Cancel" : "New Workflow"}
          </Button>
        </div>
      </div>

      {showCreate && (
        <div className="mb-6 rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Create Workflow
          </h2>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="name">Name</Label>
              <Input
                id="name"
                placeholder="My Workflow"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                placeholder="What does this workflow do?"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            {error && (
              <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
            )}
            <Button type="submit" disabled={creating}>
              {creating ? "Creating..." : "Create Workflow"}
            </Button>
          </form>
        </div>
      )}

      {loading ? (
        <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>
      ) : workflows.length === 0 ? (
        <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-600 dark:text-zinc-400">
            No workflows yet. Create your first workflow to get started.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {workflows.map((wf) => (
            <div
              key={wf.id}
              className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex-1">
                <div className="flex items-center gap-3">
                  <h3 className="font-medium text-black dark:text-zinc-50">
                    {wf.name}
                  </h3>
                  {wf.is_deployed && (
                    <span className="rounded bg-green-50 px-2 py-0.5 text-xs text-green-700 dark:bg-green-900/30 dark:text-green-300">
                      Deployed
                    </span>
                  )}
                  <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                    {wf.graph.nodes.length} nodes
                  </span>
                </div>
                {wf.description && (
                  <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                    {wf.description}
                  </p>
                )}
                {wf.is_deployed && wf.slug && (
                  <p className="mt-1 text-xs text-zinc-400 font-mono">
                    POST /api/workflows/deployed/{wf.slug}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Link href={`/dashboard/${projectId}/workflows/${wf.id}`}>
                  <Button variant="outline" size="sm">
                    Edit
                  </Button>
                </Link>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleDelete(wf.id)}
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
