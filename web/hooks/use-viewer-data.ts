"use client";

import useSWR from "swr";

import { useDataSource } from "@/lib/data-source-context";
import type { Checkpoint, Protein, ProteinSummary, Results } from "@/lib/types";

/** Checkpoints and structures never change for a given id, so SWR need not refetch on focus. */
const STABLE = { revalidateOnFocus: false, revalidateIfStale: false } as const;

export function useCheckpoints() {
  const source = useDataSource();
  return useSWR<Checkpoint[], Error>("checkpoints", () => source.checkpoints(), STABLE);
}

export function useProteinList() {
  const source = useDataSource();
  return useSWR<ProteinSummary[], Error>("proteins", () => source.proteins(), STABLE);
}

export function useProtein(name: string | null) {
  const source = useDataSource();
  return useSWR<Protein, Error>(name ? ["protein", name] : null, () => source.protein(name!), STABLE);
}

/** Keeps the previous profile on screen while the next checkpoint loads, so the colours never flash. */
export function useProfile(name: string | null, step: number | null) {
  const source = useDataSource();
  return useSWR<number[], Error>(
    name !== null && step !== null ? ["profile", name, step] : null,
    () => source.profile(name!, step!),
    { ...STABLE, keepPreviousData: true },
  );
}

export function useResults() {
  const source = useDataSource();
  return useSWR<Results, Error>("results", () => source.results(), STABLE);
}
