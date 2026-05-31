"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ReactFlow,
  addEdge,
  applyNodeChanges,
  applyEdgeChanges,
  Background,
  Controls,
  MiniMap,
  type Node,
  type Edge,
  type NodeChange,
  type EdgeChange,
  type Connection,
  Handle,
  Position,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

// =============================================================================
// Custom node types
// =============================================================================

const NODE_TYPES_LIST = [
  { type: "trigger", label: "Trigger", color: "#22c55e", icon: "▶" },
  { type: "condition", label: "Condition", color: "#eab308", icon: "❓" },
  { type: "agent", label: "Agent", color: "#3b82f6", icon: "🤖" },
  { type: "http", label: "HTTP", color: "#a855f7", icon: "🌐" },
  { type: "code", label: "Code", color: "#f97316", icon: "💻" },
];

function getNodeColor(type: string) {
  return NODE_TYPES_LIST.find((t) => t.type === type)?.color || "#6b7280";
}

function getNodeIcon(type: string) {
  return NODE_TYPES_LIST.find((t) => t.type === type)?.icon || "📦";
}

// Custom node component
function CustomNode({ data }: { data: Record<string, unknown> }) {
  const nodeType = (data.nodeType as string) || "trigger";
  const color = getNodeColor(nodeType);
  const icon = getNodeIcon(nodeType);

  return (
    <div
      className="rounded-lg border-2 bg-white px-4 py-3 shadow-sm dark:bg-zinc-950 min-w-[140px]"
      style={{ borderColor: color }}
    >
      <Handle type="target" position={Position.Top} className="!bg-zinc-400" />
      <div className="flex items-center gap-2">
        <span className="text-lg">{icon}</span>
        <div>
          <p className="text-xs font-medium" style={{ color }}>
            {nodeType}
          </p>
          <p className="text-sm font-semibold text-black dark:text-zinc-50">
            {String(data.label || "Node")}
          </p>
        </div>
      </div>
      <Handle
        type="source"
        position={Position.Bottom}
        className="!bg-zinc-400"
      />
    </div>
  );
}

const nodeTypes = { custom: CustomNode };

// =============================================================================
// Node properties panel
// =============================================================================

function NodeProperties({
  node,
  onUpdate,
  onClose,
  agents,
}: {
  node: Node;
  onUpdate: (data: Record<string, unknown>) => void;
  onClose: () => void;
  agents: Array<{ id: string; name: string }>;
}) {
  const data = node.data as Record<string, unknown>;
  const nodeType = (data.nodeType as string) || "trigger";
  const config = (data.config as Record<string, unknown>) || {};

  const [label, setLabel] = useState(String(data.label || ""));
  const [configJson, setConfigJson] = useState(JSON.stringify(config, null, 2));

  const handleSave = () => {
    let parsedConfig = {};
    try {
      parsedConfig = JSON.parse(configJson);
    } catch {
      // keep existing config
    }
    onUpdate({ label, nodeType, config: parsedConfig });
  };

  return (
    <div className="w-72 border-l border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950 overflow-auto">
      <div className="flex items-center justify-between mb-4">
        <h3 className="font-semibold text-black dark:text-zinc-50">
          Properties
        </h3>
        <Button variant="outline" size="sm" onClick={onClose}>
          ✕
        </Button>
      </div>

      <div className="space-y-4">
        <div className="space-y-2">
          <Label>Node Type</Label>
          <p className="text-sm text-zinc-600 dark:text-zinc-400">{nodeType}</p>
        </div>

        <div className="space-y-2">
          <Label htmlFor="node-label">Label</Label>
          <Input
            id="node-label"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
          />
        </div>

        {nodeType === "agent" && agents.length > 0 && (
          <div className="space-y-2">
            <Label>Agent</Label>
            <select
              className="w-full rounded border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-800 dark:bg-zinc-950"
              value={String(config.agent_id || "")}
              onChange={(e) => {
                const newConfig = { ...config, agent_id: e.target.value };
                setConfigJson(JSON.stringify(newConfig, null, 2));
              }}
            >
              <option value="">Select agent...</option>
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="space-y-2">
          <Label htmlFor="node-config">Config (JSON)</Label>
          <textarea
            id="node-config"
            className="w-full rounded border border-zinc-200 bg-white px-3 py-2 text-xs font-mono dark:border-zinc-800 dark:bg-zinc-950 min-h-[120px]"
            value={configJson}
            onChange={(e) => setConfigJson(e.target.value)}
          />
        </div>

        <Button onClick={handleSave} className="w-full">
          Save
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Main editor page
// =============================================================================

export default function WorkflowEditorPage({
  params,
}: {
  params: Promise<{ projectId: string; workflowId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [workflowId, setWorkflowId] = useState("");
  const [workflowName, setWorkflowName] = useState("");
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  const [agents, setAgents] = useState<Array<{ id: string; name: string }>>([]);
  const [saving, setSaving] = useState(false);
  const [deploying, setDeploying] = useState(false);
  const [isDeployed, setIsDeployed] = useState(false);
  const [slug, setSlug] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const supabase = createClient();

  const fetchWorkflow = useCallback(async (pid: string, wid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const headers = { Authorization: `Bearer ${session.access_token}` };

    const [wfRes, agentsRes] = await Promise.all([
      fetch(`/api/workflows/${wid}`, { headers }),
      fetch(`/api/agents?project_id=${pid}`, { headers }),
    ]);

    if (wfRes.ok) {
      const wf = await wfRes.json();
      setWorkflowName(wf.name);
      setIsDeployed(wf.is_deployed);
      setSlug(wf.slug);

      // Convert graph nodes to React Flow format
      const rfNodes = (wf.graph.nodes || []).map(
        (n: Record<string, unknown>) => ({
          ...n,
          type: "custom",
          data: { ...((n.data as Record<string, unknown>) || {}), nodeType: n.type },
        })
      );
      setNodes(rfNodes);
      setEdges(wf.graph.edges || []);
    }

    if (agentsRes.ok) {
      const agentsData = await agentsRes.json();
      setAgents(agentsData.map((a: Record<string, unknown>) => ({ id: a.id as string, name: a.name as string })));
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    params.then(({ projectId: pid, workflowId: wid }) => {
      setProjectId(pid);
      setWorkflowId(wid);
      fetchWorkflow(pid, wid);
    });
  }, [params, fetchWorkflow]);

  const onNodesChange = useCallback(
    (changes: NodeChange[]) =>
      setNodes((nds) => applyNodeChanges(changes, nds)),
    []
  );

  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) =>
      setEdges((eds) => applyEdgeChanges(changes, eds)),
    []
  );

  const onConnect = useCallback(
    (connection: Connection) =>
      setEdges((eds) => addEdge({ ...connection, animated: true }, eds)),
    []
  );

  const onNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => setSelectedNode(node),
    []
  );

  const onPaneClick = useCallback(() => setSelectedNode(null), []);

  const addNode = (type: string) => {
    const id = `${type}_${Date.now()}`;
    const newNode: Node = {
      id,
      type: "custom",
      position: { x: 250, y: (nodes.length + 1) * 120 },
      data: {
        label: NODE_TYPES_LIST.find((t) => t.type === type)?.label || type,
        nodeType: type,
        config: {},
      },
    };
    setNodes((nds) => [...nds, newNode]);
  };

  const updateNodeData = (nodeId: string, newData: Record<string, unknown>) => {
    setNodes((nds) =>
      nds.map((n) =>
        n.id === nodeId ? { ...n, data: { ...n.data, ...newData } } : n
      )
    );
    setSelectedNode(null);
  };

  const saveWorkflow = async () => {
    setSaving(true);
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    // Convert nodes back to storage format (strip React Flow's 'type: custom')
    const graphNodes = nodes.map((n) => ({
      id: n.id,
      type: (n.data as Record<string, unknown>).nodeType as string,
      position: n.position,
      data: {
        label: (n.data as Record<string, unknown>).label,
        config: (n.data as Record<string, unknown>).config,
      },
    }));

    await fetch(`/api/workflows/${workflowId}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({ graph: { nodes: graphNodes, edges } }),
    });
    setSaving(false);
  };

  const deployWorkflow = async () => {
    setDeploying(true);
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    // Save first
    await saveWorkflow();

    const res = await fetch(`/api/workflows/${workflowId}/deploy`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access_token}` },
    });

    if (res.ok) {
      const data = await res.json();
      setIsDeployed(true);
      setSlug(data.slug);
    }
    setDeploying(false);
  };

  if (loading) {
    return <p className="text-zinc-600 dark:text-zinc-400 p-6">Loading...</p>;
  }

  return (
    <div className="flex h-[calc(100vh-7rem)]">
      {/* Node palette */}
      <div className="w-48 shrink-0 border-r border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center justify-between mb-3">
          <Link href={`/dashboard/${projectId}/workflows`}>
            <Button variant="outline" size="sm">
              ←
            </Button>
          </Link>
          <h3 className="text-sm font-semibold text-zinc-600 dark:text-zinc-400">
            Nodes
          </h3>
        </div>
        <div className="space-y-2">
          {NODE_TYPES_LIST.map((nt) => (
            <button
              key={nt.type}
              onClick={() => addNode(nt.type)}
              className="w-full flex items-center gap-2 rounded border border-zinc-200 px-3 py-2 text-sm text-left hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900"
            >
              <span>{nt.icon}</span>
              <span className="text-black dark:text-zinc-50">{nt.label}</span>
            </button>
          ))}
        </div>

        <div className="mt-4 space-y-2">
          <Button onClick={saveWorkflow} disabled={saving} className="w-full" size="sm">
            {saving ? "Saving..." : "Save"}
          </Button>
          <Button
            onClick={deployWorkflow}
            disabled={deploying}
            variant="outline"
            className="w-full"
            size="sm"
          >
            {deploying ? "Deploying..." : "Deploy"}
          </Button>
        </div>

        {isDeployed && slug && (
          <div className="mt-3 rounded bg-green-50 p-2 dark:bg-green-900/20">
            <p className="text-xs text-green-700 dark:text-green-300">
              Deployed!
            </p>
            <p className="text-xs font-mono text-green-600 dark:text-green-400 break-all">
              POST /api/workflows/deployed/{slug}
            </p>
          </div>
        )}
      </div>

      {/* React Flow canvas */}
      <div className="flex-1">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeClick={onNodeClick}
          onPaneClick={onPaneClick}
          nodeTypes={nodeTypes}
          fitView
          className="bg-zinc-50 dark:bg-black"
        >
          <Background />
          <Controls />
          <MiniMap />
        </ReactFlow>
      </div>

      {/* Properties panel */}
      {selectedNode && (
        <NodeProperties
          node={selectedNode}
          onUpdate={(data) => updateNodeData(selectedNode.id, data)}
          onClose={() => setSelectedNode(null)}
          agents={agents}
        />
      )}
    </div>
  );
}
