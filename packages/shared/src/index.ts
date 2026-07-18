export type AgentName = "orchestrator" | "memory" | "planner" | "workspace";

export interface ApiResponse<T> {
  data: T;
  error: null | string;
}

export interface HealthResponse {
  status: "ok";
}
