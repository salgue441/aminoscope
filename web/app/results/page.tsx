import type { Metadata } from "next";

import { ResultsPanel } from "@/components/organisms/results-panel";
import { ArticleTemplate } from "@/components/templates/article-template";

export const metadata: Metadata = { title: "Results" };

export default function ResultsPage() {
  return (
    <ArticleTemplate
      title="Results"
      intro="Every number here was measured on one laptop GPU. The models are small and undertrained, so read the table as a baseline, not a leaderboard."
    >
      <ResultsPanel />
    </ArticleTemplate>
  );
}
