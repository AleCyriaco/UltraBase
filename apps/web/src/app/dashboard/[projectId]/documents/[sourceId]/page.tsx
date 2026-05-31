"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";

interface SourceDetail {
  id: string;
  project_id: string;
  name: string;
  type: string;
  status: string;
  original_text: string | null;
  extracted_text: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

interface Chunk {
  id: string;
  content: string;
  token_count: number;
  chunk_index: number;
}

export default function SourceDetailPage({
  params,
}: {
  params: Promise<{ projectId: string; sourceId: string }>;
}) {
  const [source, setSource] = useState<SourceDetail | null>(null);
  const [chunks, setChunks] = useState<Chunk[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"extracted" | "chunks">("extracted");
  const [projectId, setProjectId] = useState("");
  const supabase = createClient();

  const fetchData = useCallback(async (pid: string, sid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const headers = { Authorization: `Bearer ${session.access_token}` };

    const [sourceRes, chunksRes] = await Promise.all([
      fetch(`/api/rag/sources/${sid}`, { headers }),
      fetch(`/api/rag/chunks/${sid}`, { headers }),
    ]);

    if (sourceRes.ok) setSource(await sourceRes.json());
    if (chunksRes.ok) setChunks(await chunksRes.json());
    setLoading(false);
  }, []);

  useEffect(() => {
    params.then(({ projectId: pid, sourceId: sid }) => {
      setProjectId(pid);
      fetchData(pid, sid);
    });
  }, [params, fetchData]);

  if (loading) {
    return <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>;
  }

  if (!source) {
    return <p className="text-zinc-600 dark:text-zinc-400">Source not found</p>;
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
            {source.name}
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            {source.type} · {chunks.length} chunks ·{" "}
            {new Date(source.created_at).toLocaleDateString()}
          </p>
        </div>
        <Link href={`/dashboard/${projectId}/documents`}>
          <Button variant="outline" size="sm">
            ← Back
          </Button>
        </Link>
      </div>

      <div className="flex gap-2 mb-4">
        <Button
          variant={activeTab === "extracted" ? "default" : "outline"}
          size="sm"
          onClick={() => setActiveTab("extracted")}
        >
          Extracted Text
        </Button>
        <Button
          variant={activeTab === "chunks" ? "default" : "outline"}
          size="sm"
          onClick={() => setActiveTab("chunks")}
        >
          Chunks ({chunks.length})
        </Button>
      </div>

      {activeTab === "extracted" ? (
        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Extracted Text
          </h2>
          <div className="max-h-[600px] overflow-auto whitespace-pre-wrap rounded bg-zinc-50 p-4 text-sm text-zinc-800 dark:bg-zinc-900 dark:text-zinc-200">
            {source.extracted_text || "No text extracted"}
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {chunks.map((chunk) => (
            <div
              key={chunk.id}
              className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-zinc-500">
                  Chunk {chunk.chunk_index + 1}
                </span>
                <span className="text-xs text-zinc-400">
                  ~{chunk.token_count} tokens
                </span>
              </div>
              <p className="text-sm text-zinc-800 dark:text-zinc-200 whitespace-pre-wrap">
                {chunk.content}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
