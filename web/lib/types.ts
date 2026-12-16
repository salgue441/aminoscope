/** Shapes of the gateway's public API (see gateway/openapi.yaml). */

export type Vec3 = [number, number, number];

export interface Checkpoint {
  step: number;
  valLoss: number | null;
  valPerplexity: number | null;
}

export interface ProteinSummary {
  name: string;
  title: string;
  length: number;
}

export interface Protein {
  name: string;
  title: string;
  sequence: string;
  /** C-alpha positions, normalised to the unit sphere. */
  coords: Vec3[];
  residueNumbers: number[];
}

export interface Profile {
  step: number;
  sensitivity: number[];
  /** Rank of each residue's constraint within the protein, 0 to 1. */
  normalized: number[];
}

export interface Results {
  updated: string;
  hardware: string;
  data: {
    release: string;
    clustersSeen: number;
    train: number;
    validation: number;
    trainResidues: number;
    homologsExcluded30: number;
    homologsExcluded50: number;
  };
  models: ModelResult[];
  notes: string[];
}

export type ModelStatus = "measured" | "training" | "planned";

export interface ModelResult {
  name: string;
  params: number | null;
  tokens: number | null;
  valPerplexity: number | null;
  spearman: number | null;
  spearmanHomologsRemoved: number | null;
  status: ModelStatus;
}

/** Everything the viewer needs, whether it comes from the gateway or from a baked file. */
export interface ViewerDataSource {
  checkpoints(): Promise<Checkpoint[]>;
  proteins(): Promise<ProteinSummary[]>;
  protein(name: string): Promise<Protein>;
  /** The normalised constraint profile of a protein at a checkpoint step. */
  profile(name: string, step: number): Promise<number[]>;
  results(): Promise<Results>;
}
