"use client";

import { useState } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface SearchResult {
  chunk_id: string;
  source_id: string;
  source_name: string;
  content: string;
  chunk_index: number;
  similarity: number | null;
  fused_rank: number;
}

export default function SearchPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [searched, setSearched] = useState(false);
  const supabase = createClient();

  // Get projectId from params on first render
  if (!projectId) {
    params.then(({ projectId: pid }) => setProjectId(pid));
  }

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    setSearching(true);
    setSearched(true);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch("/api/rag/search", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({
        project_id: projectId,
        query: query.trim(),
        limit: 10,
      }),
    });

    if (res.ok) {
      setResults(await res.json());
    }
    setSearching(false);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
            Search
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Search across your knowledge base with hybrid vector + keyword search
          </p>
        </div>
        <Link href={`/dashboard/${projectId}`}>
          <Button variant="outline" size="sm">
            ← Back
          </Button>
        </Link>
      </div>

      <form onSubmit={handleSearch} className="flex gap-3 mb-6">
        <Input
          placeholder="Search your documents..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1"
        />
        <Button type="submit" disabled={searching || !query.trim()}>
          {searching ? "Searching..." : "Search"}
        </Button>
      </form>

      {searched && !searching && results.length === 0 && (
        <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-600 dark:text-zinc-400">
            No results found. Try a different query.
          </p>
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-4">
          <p className="text-sm text-zinc-500">
            {results.length} result{results.length !== 1 ? "s" : ""} found
          </p>
          {results.map((result, i) => (
            <div
              key={result.chunk_id}
              className="rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-3">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-zinc-100 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                    {i + 1}
                  </span>
                  <Link
                    href={`/dashboard/${projectId}/documents/${result.source_id}`}
                    className="font-medium text-black hover:underline dark:text-zinc-50"
                  >
                    {result.source_name}
                  </Link>
                  <span className="text-xs text-zinc-500">
                    chunk {result.chunk_index + 1}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-zinc-500">
                  {result.similarity !== null && (
                    <span>
                      similarity: {(result.similarity * 100).toFixed(1)}%
                    </span>
                  )}
                  <span>
                    score: {result.fused_rank.toFixed(4)}
                  </span>
                </div>
              </div>
              <p className="text-sm text-zinc-700 dark:text-zinc-300 whitespace-pre-wrap leading-relaxed">
                {result.content}
              </p>
            </div>
          ))}
        </div>
      )}

      {!searched && (
        <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-600 dark:text-zinc-400">
            Enter a query to search across all documents in this project.
          </p>
        </div>
      )}
    </div>
  );
}
