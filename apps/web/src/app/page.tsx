import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function Home() {
  return (
    <div className="flex flex-col flex-1 items-center justify-center bg-zinc-50 font-sans dark:bg-black">
      <main className="flex flex-1 w-full max-w-3xl flex-col items-center justify-center gap-12 py-32 px-16 bg-white dark:bg-black">
        <div className="flex flex-col items-center gap-4 text-center">
          <h1 className="text-5xl font-bold tracking-tight text-black dark:text-zinc-50">
            UltraBase
          </h1>
          <p className="max-w-lg text-lg leading-8 text-zinc-600 dark:text-zinc-400">
            Postgres + RAG + agents + visual workflows, in one self-hostable
            backend. MIT-licensed. Bring your own LLM keys.
          </p>
        </div>

        <div className="flex flex-col gap-4 sm:flex-row">
          <Button size="lg" render={<Link href="/docs" />}>
            Get Started
          </Button>
          <Button
            variant="outline"
            size="lg"
            render={
              <a
                href="https://github.com/your-org/UltraBase"
                target="_blank"
                rel="noopener noreferrer"
              />
            }
          >
            GitHub
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 w-full max-w-xl">
          <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-6">
            <h3 className="font-semibold text-black dark:text-zinc-50">
              BaaS Layer
            </h3>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              Per-project Postgres with RLS, auth, storage, and auto-generated
              REST API.
            </p>
          </div>
          <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-6">
            <h3 className="font-semibold text-black dark:text-zinc-50">
              RAG Pipeline
            </h3>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              Upload docs, extract, chunk, embed. Hybrid search with reranking
              and citations.
            </p>
          </div>
          <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-6">
            <h3 className="font-semibold text-black dark:text-zinc-50">
              Agent Runtime
            </h3>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              ReAct agents with multiple LLMs, tools, streaming, and full run
              logging.
            </p>
          </div>
          <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 p-6">
            <h3 className="font-semibold text-black dark:text-zinc-50">
              Workflow Builder
            </h3>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              Visual DAG editor for trigger, condition, agent, HTTP, and code
              nodes.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
