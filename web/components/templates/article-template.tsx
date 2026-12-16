import type { ReactNode } from "react";

interface Props {
  title: string;
  intro: string;
  children: ReactNode;
}

export function ArticleTemplate({ title, intro, children }: Props) {
  return (
    <article className="mx-auto w-full max-w-6xl px-5 py-12 sm:px-8">
      <header className="mb-10 max-w-2xl">
        <h1 className="font-heading text-4xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-3 text-lg leading-relaxed text-muted-foreground">{intro}</p>
      </header>
      {children}
    </article>
  );
}
