"use client";

import { StatFigure } from "@/components/atoms/stat-figure";
import { ErrorNotice } from "@/components/molecules/error-notice";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useResults } from "@/hooks/use-viewer-data";
import { formatCount, formatParams, formatPerplexity, formatSpearman, formatTokens } from "@/lib/format";
import type { ModelStatus } from "@/lib/types";

const STATUS: Record<ModelStatus, { label: string; variant: "default" | "secondary" | "outline" }> = {
  measured: { label: "Measured", variant: "default" },
  training: { label: "Training", variant: "secondary" },
  planned: { label: "Planned", variant: "outline" },
};

export function ResultsPanel() {
  const { data, error, mutate } = useResults();

  if (error) {
    return <ErrorNotice title="Results did not load" message={error.message} onRetry={() => void mutate()} />;
  }
  if (!data) {
    return (
      <div data-testid="results-loading" className="space-y-4">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-56 w-full" />
      </div>
    );
  }

  const { data: counts } = data;
  return (
    <div className="space-y-10">
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 sm:grid-cols-4">
        <StatFigure value={formatCount(counts.clustersSeen)} label="UniRef50 clusters seen" />
        <StatFigure value={formatCount(counts.train)} label="clusters for training" />
        <StatFigure value={formatCount(counts.trainResidues)} label="training residues" />
        <StatFigure value={formatCount(counts.homologsExcluded30)} label="homologs held out at 30% identity" />
      </dl>

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Model</TableHead>
            <TableHead className="text-right">Parameters</TableHead>
            <TableHead className="text-right">Tokens seen</TableHead>
            <TableHead className="text-right">Validation perplexity</TableHead>
            <TableHead className="text-right">ProteinGym Spearman</TableHead>
            <TableHead className="text-right">Homologs removed</TableHead>
            <TableHead>Status</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody className="tabular-nums">
          {data.models.map((model) => (
            <TableRow key={model.name}>
              <TableCell className="font-medium">{model.name}</TableCell>
              <TableCell className="text-right">{formatParams(model.params)}</TableCell>
              <TableCell className="text-right">{formatTokens(model.tokens)}</TableCell>
              <TableCell className="text-right">{formatPerplexity(model.valPerplexity)}</TableCell>
              <TableCell className="text-right">{formatSpearman(model.spearman)}</TableCell>
              <TableCell className="text-right">{formatSpearman(model.spearmanHomologsRemoved)}</TableCell>
              <TableCell>
                <Badge variant={STATUS[model.status].variant}>{STATUS[model.status].label}</Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>

      <div className="max-w-prose space-y-2 text-sm text-muted-foreground">
        {data.notes.map((note) => (
          <p key={note}>{note}</p>
        ))}
        <p>
          Measured on {data.hardware}. Updated {data.updated}.
        </p>
      </div>
    </div>
  );
}
