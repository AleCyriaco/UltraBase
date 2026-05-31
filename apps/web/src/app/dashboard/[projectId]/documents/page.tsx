"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface RagSource {
  id: string;
  project_id: string;
  name: string;
  type: string;
  status: string;
  error_message: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export default function DocumentsPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [sources, setSources] = useState<RagSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [addMode, setAddMode] = useState<"text" | "url" | "file">("text");
  const [name, setName] = useState("");
  const [content, setContent] = useState("");
  const [url, setUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const supabase = createClient();

  const fetchSources = useCallback(async (pid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch(`/api/rag/sources?project_id=${pid}`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (res.ok) {
      setSources(await res.json());
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    params.then(({ projectId: pid }) => {
      setProjectId(pid);
      fetchSources(pid);
    });
  }, [params, fetchSources]);

  const handleSubmitText = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch("/api/rag/sources", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({
        name,
        type: addMode === "url" ? "url" : "text",
        content: addMode === "url" ? url : content,
        project_id: projectId,
      }),
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Failed to create source");
    } else {
      setShowAdd(false);
      setName("");
      setContent("");
      setUrl("");
      fetchSources(projectId);
    }
    setSubmitting(false);
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setSubmitting(true);
    setError(null);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`/api/rag/sources/upload?project_id=${projectId}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access_token}` },
      body: formData,
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Upload failed");
    } else {
      setShowAdd(false);
      fetchSources(projectId);
    }
    setSubmitting(false);
  };

  const handleDelete = async (sourceId: string) => {
    if (!confirm("Delete this source and all its chunks?")) return;

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    await fetch(`/api/rag/sources/${sourceId}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    fetchSources(projectId);
  };

  const statusColor = (status: string) => {
    switch (status) {
      case "ready":
        return "text-green-600 dark:text-green-400";
      case "processing":
        return "text-yellow-600 dark:text-yellow-400";
      case "error":
        return "text-red-600 dark:text-red-400";
      default:
        return "text-zinc-500";
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
            Documents
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Upload documents to build your knowledge base
          </p>
        </div>
        <div className="flex gap-2">
          <Link href={`/dashboard/${projectId}`}>
            <Button variant="outline" size="sm">
              ← Back
            </Button>
          </Link>
          <Button onClick={() => setShowAdd(!showAdd)}>
            {showAdd ? "Cancel" : "Add Source"}
          </Button>
        </div>
      </div>

      {showAdd && (
        <div className="mb-6 rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <div className="flex gap-2 mb-4">
            <Button
              variant={addMode === "text" ? "default" : "outline"}
              size="sm"
              onClick={() => setAddMode("text")}
            >
              Text
            </Button>
            <Button
              variant={addMode === "url" ? "default" : "outline"}
              size="sm"
              onClick={() => setAddMode("url")}
            >
              URL
            </Button>
            <Button
              variant={addMode === "file" ? "default" : "outline"}
              size="sm"
              onClick={() => setAddMode("file")}
            >
              File Upload
            </Button>
          </div>

          {addMode === "file" ? (
            <div>
              <input
                type="file"
                id="rag-file"
                onChange={handleFileUpload}
                className="hidden"
                accept=".pdf,.docx,.doc,.html,.htm,.txt,.md,.csv,.json"
              />
              <Button
                variant="outline"
                onClick={() => document.getElementById("rag-file")?.click()}
                disabled={submitting}
              >
                {submitting ? "Processing..." : "Choose File"}
              </Button>
              <p className="mt-2 text-xs text-zinc-500">
                Supported: PDF, DOCX, HTML, TXT, MD, CSV, JSON
              </p>
            </div>
          ) : (
            <form onSubmit={handleSubmitText} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  placeholder={addMode === "url" ? "My Website" : "My Document"}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>
              {addMode === "url" ? (
                <div className="space-y-2">
                  <Label htmlFor="url">URL</Label>
                  <Input
                    id="url"
                    placeholder="https://example.com/article"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    required
                  />
                </div>
              ) : (
                <div className="space-y-2">
                  <Label htmlFor="content">Content</Label>
                  <textarea
                    id="content"
                    className="w-full rounded-md border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-800 dark:bg-zinc-950 min-h-[120px]"
                    placeholder="Paste your text content here..."
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    required
                  />
                </div>
              )}
              {error && (
                <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
              )}
              <Button type="submit" disabled={submitting}>
                {submitting ? "Processing..." : "Add Source"}
              </Button>
            </form>
          )}
          {error && addMode === "file" && (
            <p className="mt-2 text-sm text-red-600 dark:text-red-400">{error}</p>
          )}
        </div>
      )}

      {loading ? (
        <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>
      ) : sources.length === 0 ? (
        <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-600 dark:text-zinc-400">
            No documents yet. Add your first source to build a knowledge base.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {sources.map((source) => (
            <div
              key={source.id}
              className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex-1">
                <div className="flex items-center gap-3">
                  <h3 className="font-medium text-black dark:text-zinc-50">
                    {source.name}
                  </h3>
                  <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                    {source.type}
                  </span>
                  <span className={`text-xs font-medium ${statusColor(source.status)}`}>
                    {source.status}
                  </span>
                </div>
                {source.error_message && (
                  <p className="mt-1 text-xs text-red-600 dark:text-red-400">
                    {source.error_message}
                  </p>
                )}
                {source.metadata &&
                  typeof source.metadata === "object" &&
                  "chunk_count" in source.metadata && (
                    <p className="mt-1 text-xs text-zinc-500">
                      {(source.metadata as Record<string, unknown>).chunk_count as number} chunks
                    </p>
                  )}
              </div>
              <div className="flex items-center gap-2">
                {source.status === "ready" && (
                  <Link href={`/dashboard/${projectId}/documents/${source.id}`}>
                    <Button variant="outline" size="sm">
                      View
                    </Button>
                  </Link>
                )}
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleDelete(source.id)}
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
