import type { Metadata } from "next";

import { ArticleTemplate } from "@/components/templates/article-template";

export const metadata: Metadata = { title: "Method" };

const SECTIONS = [
  {
    title: "What the colours mean",
    body: "For each residue the model is asked to guess the amino acid after the residue is hidden, and then after it is swapped for each of the 19 others. The average loss over those swaps is the residue's sensitivity. Sensitivities are ranked within the protein, so the stain shows which positions the model treats as most constrained, not an absolute score.",
  },
  {
    title: "How the model is trained",
    body: "A rotary-position encoder is trained from scratch with masked language modelling on UniRef50. Sequences are split by cluster hash so a cluster never straddles training and validation. Checkpoints are kept on a log-spaced schedule so early training is visible.",
  },
  {
    title: "How it is scored",
    body: "ProteinGym substitution assays are scored zero-shot with masked marginals and compared by Spearman correlation. A BLOSUM62 baseline and a randomly initialised network are scored the same way, because beating them is the minimum bar.",
  },
  {
    title: "Guarding against leakage",
    body: "Evaluation proteins can have homologs in the training set. MMseqs2 finds training sequences within 30% and 50% identity of every ProteinGym target, and a second model is trained with those held out. The gap between the two scores measures how much of the first score was memorisation.",
  },
  {
    title: "How the pieces fit",
    body: "This page talks to a Go gateway that owns routing, caching, rate limiting and the example structures. The gateway calls a private Python service only for what needs PyTorch: listing checkpoints and computing profiles.",
  },
];

export default function MethodPage() {
  return (
    <ArticleTemplate title="Method" intro="How the stain is computed, how the model is trained, and how the results are kept honest.">
      <div className="max-w-prose space-y-8">
        {SECTIONS.map((section) => (
          <section key={section.title}>
            <h2 className="font-heading text-2xl font-semibold tracking-tight">{section.title}</h2>
            <p className="mt-2 leading-relaxed text-muted-foreground">{section.body}</p>
          </section>
        ))}
      </div>
    </ArticleTemplate>
  );
}
