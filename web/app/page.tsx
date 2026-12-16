import { Workbench } from "@/components/organisms/workbench";

export default function HomePage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-10 sm:px-8">
      <header className="mb-10 max-w-2xl">
        <h1 className="font-heading text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
          See what a protein model learns, one checkpoint at a time
        </h1>
        <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
          Each residue is stained by how strongly the model resists changing it. Step through
          training from the first checkpoint to the last and watch the stain develop, or switch to
          chain position to follow the backbone from one end to the other.
        </p>
      </header>
      <Workbench />
    </div>
  );
}
