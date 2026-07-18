export type ChatRole = "user" | "assistant";
export type Tone = "neutral" | "info" | "success" | "warning";

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  timestamp: string;
  status?: string;
}

export interface TimelineItem {
  id: string;
  title: string;
  phase: string;
  agentName: string;
  message: string;
  durationLabel: string;
  tone: Tone;
}

export interface AgentCard {
  id: string;
  name: string;
  status: string;
  durationLabel: string;
  summary: string;
}

export interface MemoryCard {
  id: string;
  title: string;
  content: string;
  source: string;
  confidenceLabel: string;
  tags: string[];
  kind: string;
}

export interface ChatSnapshot {
  answer: string;
  timeline: TimelineItem[];
  agents: AgentCard[];
  memories: MemoryCard[];
}

const fallbackTimeline: TimelineItem[] = [
  {
    id: "demo-timeline-1",
    title: "Memory lookup",
    phase: "started",
    agentName: "memory",
    message: "Searching for relevant long term context.",
    durationLabel: "120 ms",
    tone: "info"
  },
  {
    id: "demo-timeline-2",
    title: "Plan synthesis",
    phase: "completed",
    agentName: "planner",
    message: "Drafted a concise action sequence.",
    durationLabel: "186 ms",
    tone: "success"
  },
  {
    id: "demo-timeline-3",
    title: "Response ready",
    phase: "completed",
    agentName: "orchestrator",
    message: "Prepared the final answer and execution trace.",
    durationLabel: "42 ms",
    tone: "neutral"
  }
];

const fallbackAgents: AgentCard[] = [
  {
    id: "demo-agent-memory",
    name: "memory",
    status: "completed",
    durationLabel: "120 ms",
    summary: "Retrieved project and preference context for the request."
  },
  {
    id: "demo-agent-planner",
    name: "planner",
    status: "completed",
    durationLabel: "186 ms",
    summary: "Mapped the request into a compact execution plan."
  },
  {
    id: "demo-agent-action",
    name: "action",
    status: "completed",
    durationLabel: "214 ms",
    summary: "Composed the final response using the orchestration output."
  }
];

const fallbackMemories: MemoryCard[] = [
  {
    id: "demo-memory-1",
    title: "Startup dashboard preference",
    content: "Keep the interface clean, minimal, and premium so the product feels launch ready.",
    source: "user preference",
    confidenceLabel: "0.92",
    tags: ["ui", "product taste"],
    kind: "preference"
  },
  {
    id: "demo-memory-2",
    title: "Frontend milestone",
    content: "The dashboard should show chat, activity, and memory in a single view.",
    source: "project context",
    confidenceLabel: "0.88",
    tags: ["frontend", "milestone"],
    kind: "project"
  },
  {
    id: "demo-memory-3",
    title: "Integration scope",
    content: "No auth, Gmail, Calendar, or voice until a later milestone.",
    source: "project constraints",
    confidenceLabel: "0.95",
    tags: ["scope", "constraints"],
    kind: "task"
  }
];

export const mockMessages: ChatMessage[] = [];
export const mockTimeline = fallbackTimeline;
export const mockAgents = fallbackAgents;
export const mockMemories = fallbackMemories;

export function formatDuration(durationMs?: number | null): string {
  if (typeof durationMs !== "number" || Number.isNaN(durationMs)) {
    return "—";
  }

  if (durationMs < 1000) {
    return `${Math.max(0, Math.round(durationMs))} ms`;
  }

  return `${(durationMs / 1000).toFixed(1)} s`;
}

export function formatClock(timestamp: string): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) {
    return "Now";
  }

  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function bestString(value: unknown): string {
  if (typeof value === "string") {
    return value;
  }

  if (!value || typeof value !== "object") {
    return "";
  }

  const record = value as Record<string, unknown>;
  const preferredKeys = ["summary", "result", "decision", "answer", "content", "message", "detail", "text"];

  for (const key of preferredKeys) {
    const candidate = record[key];
    if (typeof candidate === "string" && candidate.trim()) {
      return candidate;
    }
  }

  for (const candidate of Object.values(record)) {
    const nested = bestString(candidate);
    if (nested) {
      return nested;
    }
  }

  return "";
}

function titleize(value: string): string {
  return value
    .split(/[._\-\s]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function toneForPhase(phase: string): Tone {
  if (phase === "completed") {
    return "success";
  }

  if (phase === "started" || phase === "thinking") {
    return "info";
  }

  if (phase === "transition") {
    return "neutral";
  }

  return "warning";
}

function statusLabel(status: unknown): string {
  if (typeof status === "string" && status.trim()) {
    return status;
  }

  return "completed";
}

function timelineLabel(event: any): string {
  if (!event) {
    return "Event";
  }

  const phase = typeof event.phase === "string" ? event.phase : "event";
  const eventType = typeof event.event_type === "string" ? event.event_type : "event";
  return titleize(phase === "transition" ? eventType : phase);
}

function buildTimeline(events: any[]): TimelineItem[] {
  return events.map((event, index) => ({
    id: String(event?.event_id ?? `${event?.event_type ?? "event"}-${index}`),
    title: timelineLabel(event),
    phase: typeof event?.phase === "string" ? event.phase : "event",
    agentName: typeof event?.agent_name === "string" ? event.agent_name : "orchestrator",
    message: typeof event?.message === "string" ? event.message : "Orchestration event",
    durationLabel: formatDuration(typeof event?.duration_ms === "number" ? event.duration_ms : undefined),
    tone: toneForPhase(typeof event?.phase === "string" ? event.phase : "event")
  }));
}

function buildAgents(orchestration: any, timeline: TimelineItem[]): AgentCard[] {
  const steps = Array.isArray(orchestration?.steps) ? orchestration.steps : [];
  const durationByAgent = new Map<string, string>();

  for (const event of timeline) {
    if (event.durationLabel !== "—") {
      durationByAgent.set(event.agentName, event.durationLabel);
    }
  }

  const cards = steps.map((step: any, index: number) => {
    const output = step?.output ?? {};
    const payload = output?.payload ?? {};
    const summary = bestString(payload) || bestString(step?.handoff) || "No summary available";
    const name = typeof step?.name === "string" ? step.name : `agent ${index + 1}`;
    const status = statusLabel(output?.status ?? step?.status);
    const rawDuration = typeof payload?.duration_ms === "number" ? payload.duration_ms : typeof output?.duration_ms === "number" ? output.duration_ms : undefined;

    return {
      id: `${name}-${index}`,
      name,
      status,
      durationLabel: durationByAgent.get(name) ?? formatDuration(rawDuration),
      summary
    } satisfies AgentCard;
  });

  return cards.length ? cards : fallbackAgents;
}

function buildMemories(orchestration: any): MemoryCard[] {
  const summary = orchestration?.summary ?? {};
  const memorySummary = summary?.memory ?? summary?.retrieved_memories ?? summary?.retrieval ?? {};
  const sourceMatches = Array.isArray(memorySummary?.matches) ? memorySummary.matches : Array.isArray(memorySummary) ? memorySummary : Array.isArray(summary?.memory_matches) ? summary.memory_matches : [];

  const cards = sourceMatches
    .map((match: any, index: number) => {
      const record = match?.record ?? match?.memory ?? match;
      const title = typeof record?.title === "string" ? record.title : `Memory ${index + 1}`;
      const content = typeof record?.content === "string" ? record.content : bestString(match) || "Relevant context used by the memory agent.";
      const source = typeof record?.source === "string" ? record.source : typeof match?.reason === "string" ? match.reason : "retrieved context";
      const confidence = typeof match?.score === "number" ? match.score : typeof record?.confidence === "number" ? record.confidence : undefined;
      const tags = Array.isArray(record?.tags) ? record.tags.filter((tag: unknown): tag is string => typeof tag === "string") : [];
      const kind = typeof record?.kind === "string" ? record.kind : "memory";

      return {
        id: String(record?.id ?? `${kind}-${index}`),
        title,
        content,
        source,
        confidenceLabel: typeof confidence === "number" ? confidence.toFixed(2) : typeof record?.confidence === "number" ? record.confidence.toFixed(2) : "0.00",
        tags,
        kind
      } satisfies MemoryCard;
    })
    .filter((card: MemoryCard) => Boolean(card.content));

  return cards.length ? cards : fallbackMemories;
}

export function normalizeChatResponse(response: any): ChatSnapshot {
  const orchestration = response?.orchestration ?? {};
  const answer = typeof response?.answer === "string" && response.answer.trim() ? response.answer : bestString(orchestration?.summary) || "Response ready.";
  const timeline = buildTimeline(Array.isArray(response?.timeline) ? response.timeline : Array.isArray(orchestration?.events) ? orchestration.events : []);
  const agents = buildAgents(orchestration, timeline);
  const memories = buildMemories(orchestration);

  return {
    answer,
    timeline: timeline.length ? timeline : fallbackTimeline,
    agents,
    memories
  };
}
