"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { FileUpload } from "@/components/file-upload";

interface Project {
  id: string;
  name: string;
  slug: string;
  org_id: string;
  created_at: string;
}

interface StorageBucket {
  id: string;
  name: string;
  public: boolean;
}

export default function ProjectPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [project, setProject] = useState<Project | null>(null);
  const [buckets, setBuckets] = useState<StorageBucket[]>([]);
  const [loading, setLoading] = useState(true);
  const [projectId, setProjectId] = useState<string>("");
  const supabase = createClient();

  useEffect(() => {
    params.then(({ projectId: pid }) => {
      setProjectId(pid);
      fetchProject(pid);
      fetchBuckets();
    });
  }, []);

  const fetchProject = async (pid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session) return;

    const res = await fetch(`/api/projects/${pid}`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });

    if (res.ok) {
      setProject(await res.json());
    }
    setLoading(false);
  };

  const fetchBuckets = async () => {
    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session) return;

    const res = await fetch("/api/storage/buckets", {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });

    if (res.ok) {
      setBuckets(await res.json());
    }
  };

  if (loading) {
    return <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>;
  }

  if (!project) {
    return <p className="text-zinc-600 dark:text-zinc-400">Project not found</p>;
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-black dark:text-zinc-50">
          {project.name}
        </h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">
          {project.slug}
        </p>
      </div>

      <div className="grid gap-6 sm:grid-cols-2">
        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Database
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            Browse and manage tables in this project&apos;s database.
          </p>
          <Link href={`/dashboard/${projectId}/tables`}>
            <Button>Open Table Editor</Button>
          </Link>
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Storage
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            {buckets.length} bucket{buckets.length !== 1 ? "s" : ""} configured
          </p>
          <div className="space-y-2 mb-4">
            {buckets.map((bucket) => (
              <div
                key={bucket.id}
                className="flex items-center justify-between rounded border border-zinc-200 px-3 py-2 dark:border-zinc-800"
              >
                <span className="text-sm text-black dark:text-zinc-50">
                  {bucket.name}
                </span>
                <span className="text-xs text-zinc-500">
                  {bucket.public ? "Public" : "Private"}
                </span>
              </div>
            ))}
          </div>
          <FileUpload />
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Documents (RAG)
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            Upload documents to build a searchable knowledge base.
          </p>
          <Link href={`/dashboard/${projectId}/documents`}>
            <Button>Manage Documents</Button>
          </Link>
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Search
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            Hybrid vector + keyword search across your knowledge base.
          </p>
          <Link href={`/dashboard/${projectId}/search`}>
            <Button>Open Search</Button>
          </Link>
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Agents
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            AI agents with tools, knowledge bases, and streaming chat.
          </p>
          <Link href={`/dashboard/${projectId}/agents`}>
            <Button>Manage Agents</Button>
          </Link>
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="mb-4 text-lg font-semibold text-black dark:text-zinc-50">
            Workflows
          </h2>
          <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
            Visual DAG workflows with triggers, conditions, agents, and HTTP.
          </p>
          <Link href={`/dashboard/${projectId}/workflows`}>
            <Button>Build Workflows</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
