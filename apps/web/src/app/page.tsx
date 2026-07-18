"use client";

import { FormEvent, useMemo, useState } from "react";
import { Bot, Clock3, Layers3, Loader2, Send, Sparkles, Zap } from "lucide-react";
import { Logo } from "@/components/Logo";

import {
  ChatMessage,
  ChatSnapshot,
  MemoryCard,
  TimelineItem,
  formatClock,
  mockAgents,
  mockMemories,
  mockTimeline,
  normalizeChatResponse
} from "@/lib/dashboard";

const seedMessages: ChatMessage[] = [
  {
    id: "seed-1",
    role: "assistant",
    content: "I’m ready to help. Ask me anything and I’ll show the live orchestration behind the answer.",
    timestamp: new Date(Date.now() - 1000 * 60 * 18).toISOString(),
    status: "ready"
  }
];

function toneStyles(tone: TimelineItem["tone"]) {
  switch (tone) {
    case "success":
      return "border-emerald-500/30 bg-emerald-500/10 text-emerald-200";
    case "warning":
      return "border-amber-500/30 bg-amber-500/10 text-amber-100";
    case "info":
      return "border-sky-500/30 bg-sky-500/10 text-sky-100";
    default:
      return "border-white/10 bg-white/5 text-white/80";
  }
}

function agentStatusTone(status: string) {
  if (status === "completed") {
    return "text-emerald-300";
  }

  if (status === "running") {
    return "text-sky-300";
  }

  return "text-white/70";
}

function MemoryChip({ memory }: { memory: MemoryCard }) {
  return (
    <article className="rounded-2xl border border-white/10 bg-white/5 p-4 shadow-[0_0_0_1px_rgba(255,255,255,0.02)] backdrop-blur">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-white">{memory.title}</p>
          <p className="mt-1 text-xs uppercase tracking-[0.24em] text-white/40">{memory.kind}</p>
        </div>
        <span className="rounded-full border border-white/10 bg-black/30 px-2.5 py-1 text-[11px] text-white/70">{memory.confidenceLabel}</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-white/70">{memory.content}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {memory.tags.map((tag) => (
          <span key={tag} className="rounded-full border border-white/10 bg-black/20 px-2 py-1 text-[11px] text-white/50">
            {tag}
          </span>
        ))}
      </div>
      <p className="mt-4 text-xs text-white/40">Source {memory.source}</p>
    </article>
  );
}

function AgentRow({ agent }: { agent: { id: string; name: string; status: string; durationLabel: string; summary: string } }) {
  return (
    <article className="rounded-2xl border border-white/10 bg-black/20 p-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-white">{agent.name}</p>
          <p className={`text-xs uppercase tracking-[0.22em] ${agentStatusTone(agent.status)}`}>{agent.status}</p>
        </div>
        <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-white/70">{agent.durationLabel}</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-white/70">{agent.summary}</p>
    </article>
  );
}

function TimelineRow({ item }: { item: TimelineItem }) {
  return (
    <li className={`rounded-2xl border p-4 ${toneStyles(item.tone)}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-white">{item.title}</p>
          <p className="mt-1 text-xs uppercase tracking-[0.22em] text-white/45">{item.agentName}</p>
        </div>
        <span className="rounded-full border border-white/10 bg-black/20 px-2.5 py-1 text-[11px] text-white/70">{item.durationLabel}</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-white/75">{item.message}</p>
      <p className="mt-3 text-xs uppercase tracking-[0.22em] text-white/45">{item.phase}</p>
    </li>
  );
}

export default function HomePage() {
  const [messages, setMessages] = useState<ChatMessage[]>(seedMessages);
  const [input, setInput] = useState("Help me understand the current orchestration state.");
  const [loading, setLoading] = useState(false);
  const [timeline, setTimeline] = useState<TimelineItem[]>(mockTimeline);
  const [agents, setAgents] = useState(mockAgents);
  const [memories, setMemories] = useState(mockMemories);
  const [statusNote, setStatusNote] = useState("Ready");

  const latestAssistant = useMemo(() => messages.filter((message) => message.role === "assistant").at(-1), [messages]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || loading) {
      return;
    }

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmed,
      timestamp: new Date().toISOString()
    };

    setMessages((current) => [...current, userMessage]);
    setLoading(true);
    setStatusNote("Thinking");
    setInput("");

    try {
      const response = await fetch(`/api/v1/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ message: trimmed })
      });

      if (!response.ok) {
        throw new Error(`Request failed with ${response.status}`);
      }

      const payload = await response.json();
      const snapshot: ChatSnapshot = normalizeChatResponse(payload);

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: snapshot.answer,
          timestamp: new Date().toISOString(),
          status: "completed"
        }
      ]);
      setTimeline(snapshot.timeline);
      setAgents(snapshot.agents);
      setMemories(snapshot.memories);
      setStatusNote("Updated from backend");
    } catch {
      const fallback: ChatSnapshot = normalizeChatResponse({});
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: "I hit a backend snag, so I’m showing the local fallback view for now.",
          timestamp: new Date().toISOString(),
          status: "fallback"
        }
      ]);
      setTimeline(fallback.timeline);
      setAgents(fallback.agents);
      setMemories(fallback.memories);
      setStatusNote("Fallback view");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-[radial-gradient(circle_at_top,#14213d_0%,#09090b_30%,#050505_100%)] text-white">
      <div className="mx-auto flex min-h-screen w-full max-w-[1600px] flex-col gap-6 px-4 py-4 lg:px-6 lg:py-6">
        <header className="flex flex-col gap-4 rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/10">
                <Logo className="h-6 w-6" />
              </div>
              <div>
                <p className="text-xs uppercase tracking-[0.3em] text-white/45">Veloq AI</p>
                <h1 className="text-2xl font-semibold tracking-tight">Startup dashboard for multi agent work</h1>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm text-white/70">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-black/20 px-3 py-2"><Zap className="h-4 w-4 text-emerald-300" /> Live orchestration</span>
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-black/20 px-3 py-2"><Layers3 className="h-4 w-4 text-sky-300" /> Timeline snapshot</span>
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-black/20 px-3 py-2"><Clock3 className="h-4 w-4 text-amber-300" /> {statusNote}</span>
          </div>
        </header>

        <section className="grid flex-1 gap-6 xl:grid-cols-[1.4fr_0.9fr]">
          <div className="flex min-h-0 flex-col gap-6">
            <section className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs uppercase tracking-[0.3em] text-white/40">Chat</p>
                  <h2 className="mt-1 text-xl font-semibold">Talk to the system</h2>
                </div>
                <span className="rounded-full border border-white/10 bg-black/20 px-3 py-1 text-xs text-white/60">{messages.length} messages</span>
              </div>

              <div className="mt-5 flex max-h-[520px] min-h-[420px] flex-col gap-4 overflow-y-auto pr-1">
                {messages.map((message) => (
                  <article key={message.id} className={`max-w-[85%] rounded-[24px] border p-4 ${message.role === "user" ? "ml-auto border-sky-500/20 bg-sky-500/12" : "border-white/10 bg-black/20"}`}>
                    <div className="flex items-center justify-between gap-4">
                      <div className="flex items-center gap-2 text-xs uppercase tracking-[0.24em] text-white/40">
                        {message.role === "user" ? <Send className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
                        <span>{message.role}</span>
                      </div>
                      <span className="text-xs text-white/35">{formatClock(message.timestamp)}</span>
                    </div>
                    <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-white/85">{message.content}</p>
                    {message.status ? <p className="mt-3 text-xs uppercase tracking-[0.22em] text-white/40">{message.status}</p> : null}
                  </article>
                ))}
                {loading ? (
                  <article className="max-w-[85%] rounded-[24px] border border-white/10 bg-black/20 p-4">
                    <div className="flex items-center gap-2 text-xs uppercase tracking-[0.24em] text-white/40">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>assistant</span>
                    </div>
                    <p className="mt-3 text-sm leading-7 text-white/70">Building the response from the orchestration snapshot.</p>
                  </article>
                ) : null}
              </div>

              <form onSubmit={handleSubmit} className="mt-5 flex items-end gap-3 rounded-[24px] border border-white/10 bg-black/25 p-3">
                <textarea
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  rows={3}
                  placeholder="Ask about the current agent state, memories, or what happened in the run."
                  className="min-h-[72px] flex-1 resize-none border-0 bg-transparent text-sm text-white outline-none placeholder:text-white/30"
                />
                <button
                  type="submit"
                  disabled={loading || !input.trim()}
                  className="inline-flex h-11 items-center gap-2 rounded-2xl bg-white px-4 text-sm font-medium text-black transition hover:bg-white/90 disabled:cursor-not-allowed disabled:bg-white/30"
                >
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  Send
                </button>
              </form>
            </section>

            <section className="grid gap-6 xl:grid-cols-2">
              <div className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-xs uppercase tracking-[0.3em] text-white/40">Agent activity</p>
                    <h2 className="mt-1 text-xl font-semibold">Agent summaries</h2>
                  </div>
                </div>
                <div className="mt-5 grid gap-3">
                  {agents.map((agent) => (
                    <AgentRow key={agent.id} agent={agent} />
                  ))}
                </div>
              </div>

              <div className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-xs uppercase tracking-[0.3em] text-white/40">Timeline</p>
                    <h2 className="mt-1 text-xl font-semibold">Event feed</h2>
                  </div>
                </div>
                <ul className="mt-5 space-y-3">
                  {timeline.map((item) => (
                    <TimelineRow key={item.id} item={item} />
                  ))}
                </ul>
              </div>
            </section>
          </div>

          <aside className="flex min-h-0 flex-col gap-6">
            <section className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs uppercase tracking-[0.3em] text-white/40">Memory</p>
                  <h2 className="mt-1 text-xl font-semibold">Retrieved context</h2>
                </div>
                <span className="rounded-full border border-white/10 bg-black/20 px-3 py-1 text-xs text-white/60">{memories.length} items</span>
              </div>
              <div className="mt-5 grid gap-3">
                {memories.map((memory) => (
                  <MemoryChip key={memory.id} memory={memory} />
                ))}
              </div>
            </section>

            <section className="rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-2xl border border-white/10 bg-white/10">
                  <Bot className="h-5 w-5 text-white/85" />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.3em] text-white/40">Response snapshot</p>
                  <h2 className="mt-1 text-lg font-semibold">Latest assistant message</h2>
                </div>
              </div>
              <p className="mt-4 rounded-[24px] border border-white/10 bg-black/20 p-4 text-sm leading-7 text-white/75">
                {latestAssistant?.content ?? "The assistant response will appear here after the next request."}
              </p>
            </section>
          </aside>
        </section>
      </div>
    </main>
  );
}
