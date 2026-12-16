import Link from "next/link";

import { ArticleTemplate } from "@/components/templates/article-template";

export default function NotFound() {
  return (
    <ArticleTemplate title="Page not found" intro="There is nothing at this address.">
      <Link href="/" className="underline underline-offset-4">
        Back to the viewer
      </Link>
    </ArticleTemplate>
  );
}
