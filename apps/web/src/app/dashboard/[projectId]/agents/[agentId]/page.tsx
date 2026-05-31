"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";

interface Agent {
  id: string;
  name: string;
  model: string;
  tools: string[];
}

interface Session {
  id: string;
  title: string;
  created_at: string;
}

interface Message {
  id: string;
  role: string;
  content: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

interface StreamEvent {
  type: string;
  data: Record<string, unknown>;
}

export default function AgentChatPage({
  params,
}: {
  params: Promise<{ projectId: string; agentId: string }>;
}) {
  const [projectId, setProjectId] = useState("");
  const [agentId, setAgentId] = useState("");
  const [agent, setAgent] = useState<Agent | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSession, setActiveSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [streamEvents, setStreamEvents] = useState<StreamEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const supabase = createClient();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const fetchAgent = useCallback(async (pid: string, aid: string) => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const headers = { Authorization: `Bearer ${session.access_token}` };

    const [agentRes, sessionsRes] = await Promise.all([
      fetch(`/api/agents/${aid}`, { headers }),
      fetch(`/api/agents/${aid}/sessions`, { headers }),
    ]);

    if (agentRes.ok) setAgent(await agentRes.json());
    if (sessionsRes.ok) setSessions(await sessionsRes.json());
    setLoading(false);
  }, []);

  const fetchMessages = useCallback(
    async (sid: string) => {
      const {
        data: { session },
      } = await supabase.auth.getSession();
      if (!session) return;

      const res = await fetch(
        `/api/agents/${agentId}/sessions/${sid}/messages`,
        { headers: { Authorization: `Bearer ${session.access_token}` } }
      );
      if (res.ok) setMessages(await res.json());
    },
    [agentId]
  );

  useEffect(() => {
    params.then(({ projectId: pid, agentId: aid }) => {
      setProjectId(pid);
      setAgentId(aid);
      fetchAgent(pid, aid);
    });
  }, [params, fetchAgent]);

  useEffect(() => {
    if (activeSession) fetchMessages(activeSession);
  }, [activeSession, fetchMessages]);

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamEvents]);

  const createSession = async () => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    const res = await fetch(`/api/agents/${agentId}/sessions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
      body: JSON.stringify({ title: "New conversation" }),
    });

    if (res.ok) {
      const newSession = await res.json();
      setSessions((prev) => [newSession, ...prev]);
      setActiveSession(newSession.id);
      setMessages([]);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !activeSession || isRunning) return;

    const userMessage = input.trim();
    setInput("");
    setIsRunning(true);
    setStreamEvents([]);

    // Add user message to UI immediately
    setMessages((prev) => [
      ...prev,
      {
        id: `temp-${Date.now()}`,
        role: "user",
        content: userMessage,
        metadata: {},
        created_at: new Date().toISOString(),
      },
    ]);

    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) return;

    try {
      const response = await fetch(
        `/api/agents/${agentId}/sessions/${activeSession}/run`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${session.access_token}`,
          },
          body: JSON.stringify({ message: userMessage }),
        }
      );

      if (!response.ok) {
        setIsRunning(false);
        return;
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      if (!reader) {
        setIsRunning(false);
        return;
      }

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            const eventType = line.slice(7).trim();
            // Next line should be the data
            continue;
          }
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              const eventType = "event"; // SSE events
              setStreamEvents((prev) => [...prev, { type: eventType, data }]);

              // If it's a done event, refresh messages
              if (data.run_id) {
                fetchMessages(activeSession);
              }
            } catch {
              // ignore parse errors
            }
          }
        }
      }

      // Refresh messages after stream ends
      await fetchMessages(activeSession);
    } catch (err) {
      console.error("Stream error:", err);
    }

    setIsRunning(false);
    setStreamEvents([]);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (loading) {
    return <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>;
  }

  if (!agent) {
    return <p className="text-zinc-600 dark:text-zinc-400">Agent not found</p>;
  }

  return (
    <div className="flex h-[calc(100vh-7rem)] gap-4">
      {/* Sessions sidebar */}
      <div className="w-56 shrink-0 flex flex-col">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-zinc-600 dark:text-zinc-400">
            Sessions
          </h2>
          <Button size="sm" variant="outline" onClick={createSession}>
            + New
          </Button>
        </div>
        <div className="flex-1 space-y-1 overflow-auto">
          {sessions.map((s) => (
            <button
              key={s.id}
              onClick={() => setActiveSession(s.id)}
              className={`w-full rounded px-3 py-2 text-left text-sm transition-colors ${
                activeSession === s.id
                  ? "bg-zinc-100 font-medium text-black dark:bg-zinc-800 dark:text-zinc-50"
                  : "text-zinc-600 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-900"
              }`}
            >
              {s.title}
            </button>
          ))}
          {sessions.length === 0 && (
            <p className="text-xs text-zinc-500 p-2">No sessions yet</p>
          )}
        </div>
        <div className="mt-3">
          <Link href={`/dashboard/${projectId}/agents`}>
            <Button variant="outline" size="sm" className="w-full">
              ← Back
            </Button>
          </Link>
        </div>
      </div>

      {/* Chat area */}
      <div className="flex flex-1 flex-col rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
        {/* Header */}
        <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <div className="flex items-center gap-3">
            <h2 className="font-medium text-black dark:text-zinc-50">
              {agent.name}
            </h2>
            <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
              {agent.model}
            </span>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-auto p-4 space-y-4">
          {!activeSession ? (
            <div className="flex h-full items-center justify-center">
              <p className="text-zinc-500 dark:text-zinc-400">
                Create a session to start chatting
              </p>
            </div>
          ) : messages.length === 0 && !isRunning ? (
            <div className="flex h-full items-center justify-center">
              <p className="text-zinc-500 dark:text-zinc-400">
                Send a message to start the conversation
              </p>
            </div>
          ) : (
            <>
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${
                    msg.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[80%] rounded-lg px-4 py-2 ${
                      msg.role === "user"
                        ? "bg-black text-white dark:bg-zinc-50 dark:text-black"
                        : msg.role === "tool"
                        ? "bg-yellow-50 text-yellow-900 dark:bg-yellow-900/20 dark:text-yellow-200 text-xs"
                        : "bg-zinc-100 text-black dark:bg-zinc-800 dark:text-zinc-50"
                    }`}
                  >
                    {msg.role === "tool" && (
                      <p className="mb-1 font-medium text-xs opacity-70">
                        🔧 Tool result
                      </p>
                    )}
                    <p className="whitespace-pre-wrap text-sm">
                      {msg.content}
                    </p>
                  </div>
                </div>
              ))}

              {/* Streaming events */}
              {isRunning && streamEvents.length > 0 && (
                <div className="flex justify-start">
                  <div className="max-w-[80%] rounded-lg bg-zinc-50 px-4 py-2 dark:bg-zinc-900">
                    {streamEvents.map((evt, i) => {
                      const d = evt.data as Record<string, unknown>;
                      const hasIteration = Boolean(d.iteration);
                      const hasName = Boolean(d.name);
                      const hasArgs = Boolean(d.arguments);
                      const hasOutput = Boolean(d.output);
                      const hasContent = Boolean(d.content);
                      return (
                        <div key={i} className="text-xs text-zinc-500 mb-1">
                          {hasIteration && (
                            <span>💭 Thinking (step {String(d.iteration)})...</span>
                          )}
                          {hasName && hasArgs && (
                            <span>🔧 Calling {String(d.name)}...</span>
                          )}
                          {hasOutput && (
                            <span>✅ Got result from {String(d.name)}</span>
                          )}
                          {hasContent && !hasIteration && !hasName && (
                            <span>✨ {String(d.content)}</span>
                          )}
                        </div>
                      );
                    })}
                    <div className="text-xs text-zinc-400 animate-pulse">
                      ●●●
                    </div>
                  </div>
                </div>
              )}

              {isRunning && streamEvents.length === 0 && (
                <div className="flex justify-start">
                  <div className="rounded-lg bg-zinc-100 px-4 py-2 dark:bg-zinc-800">
                    <div className="text-sm text-zinc-500 animate-pulse">
                      Agent is thinking...
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        {activeSession && (
          <div className="border-t border-zinc-200 p-4 dark:border-zinc-800">
            <div className="flex gap-3">
              <textarea
                className="flex-1 rounded-md border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-800 dark:bg-zinc-950 resize-none"
                placeholder="Type your message..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                rows={1}
                disabled={isRunning}
              />
              <Button
                onClick={handleSend}
                disabled={isRunning || !input.trim()}
              >
                {isRunning ? "..." : "Send"}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
