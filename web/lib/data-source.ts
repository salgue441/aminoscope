import type { Checkpoint, Profile, Protein, ProteinSummary, Results, ViewerDataSource } from "@/lib/types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(fetchImpl: typeof fetch, url: string): Promise<T> {
  let response: Response;
  try {
    response = await fetchImpl(url, { headers: { Accept: "application/json" } });
  } catch {
    throw new ApiError(0, "network", "Could not reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const envelope = await response
      .json()
      .then((body: { error?: { code?: string; message?: string } }) => body.error)
      .catch(() => undefined);
    throw new ApiError(
      response.status,
      envelope?.code ?? "http_error",
      envelope?.message ?? `The server answered with status ${response.status}.`,
    );
  }
  return (await response.json()) as T;
}

/** Talks to the Go gateway (through the Next.js rewrite, so there is no CORS to configure). */
export function createHttpSource(baseUrl: string, fetchImpl: typeof fetch = fetch): ViewerDataSource {
  const get = <T>(path: string) => request<T>(fetchImpl, `${baseUrl}${path}`);
  return {
    checkpoints: () => get<Checkpoint[]>("/checkpoints"),
    proteins: () => get<ProteinSummary[]>("/proteins"),
    protein: (name) => get<Protein>(`/proteins/${encodeURIComponent(name)}`),
    profile: async (name, step) =>
      (await get<Profile>(`/proteins/${encodeURIComponent(name)}/profile?step=${step}`)).normalized,
    results: () => get<Results>("/results"),
  };
}

/** The document written by `gateway export`: every protein at every checkpoint. */
export interface StaticData {
  checkpoints: Checkpoint[];
  proteins: (Protein & { profiles: Record<string, number[]> })[];
}

/** Serves the viewer from a baked document, with no backend at all. */
export function createStaticSource(data: StaticData, results: Results): ViewerDataSource {
  const find = (name: string) => {
    const protein = data.proteins.find((p) => p.name === name);
    if (!protein) throw new ApiError(404, "protein_not_found", `No protein named ${name}.`);
    return protein;
  };
  return {
    checkpoints: async () => data.checkpoints,
    proteins: async () =>
      data.proteins.map((p) => ({ name: p.name, title: p.title, length: p.sequence.length })),
    protein: async (name) => {
      const { title, sequence, coords, residueNumbers } = find(name);
      return { name, title, sequence, coords, residueNumbers };
    },
    profile: async (name, step) => {
      const profile = find(name).profiles[String(step)];
      if (!profile) throw new ApiError(404, "step_not_found", `No checkpoint at step ${step}.`);
      return profile;
    },
    results: async () => results,
  };
}

export async function loadStaticSource(
  dataUrl: string,
  resultsUrl: string,
  fetchImpl: typeof fetch = fetch,
): Promise<ViewerDataSource> {
  const [data, results] = await Promise.all([
    request<StaticData>(fetchImpl, dataUrl),
    request<Results>(fetchImpl, resultsUrl),
  ]);
  return createStaticSource(data, results);
}

/** Defers building a source until first use; a failed load is retried on the next call. */
export function createLazySource(load: () => Promise<ViewerDataSource>): ViewerDataSource {
  let pending: Promise<ViewerDataSource> | null = null;
  const resolve = () => {
    pending ??= load().catch((error) => {
      pending = null;
      throw error;
    });
    return pending;
  };
  return {
    checkpoints: async () => (await resolve()).checkpoints(),
    proteins: async () => (await resolve()).proteins(),
    protein: async (name) => (await resolve()).protein(name),
    profile: async (name, step) => (await resolve()).profile(name, step),
    results: async () => (await resolve()).results(),
  };
}
