# Aminoscope web

Next.js (App Router, no `src/`), TypeScript, Tailwind and shadcn/ui. It shows what a protein language
model learns as it trains, and lists the evaluation results.

## Run it

```bash
pnpm install
pnpm dev                 # http://localhost:3000, needs the Go gateway (default http://127.0.0.1:8080)
pnpm test                # Vitest
pnpm coverage            # with coverage thresholds
pnpm build               # gateway mode
pnpm build:static        # backend-free site in out/ (needs public/demo-data.json and public/results.json)
```

Set `GATEWAY_URL` to point the rewrite at another gateway. The destination is fixed at build time.

## Data modes

The UI never knows where its data comes from. Components call hooks, hooks call a `ViewerDataSource`
(`lib/types.ts`), and `lib/default-source.ts` picks the implementation:

| Mode | `NEXT_PUBLIC_DATA_MODE` | Source |
|------|------------------------|--------|
| Gateway (default) | unset | `/api/gateway/*`, rewritten by Next to the Go gateway |
| Static | `static` | `/demo-data.json` and `/results.json`, loaded once, no backend |

Regenerate the baked file from a running stack with `make demo-data`.

## Five component levels

Each level imports only from the levels below it. Data fetching lives in hooks and in exactly one
organism, so everything beneath it is pure and easy to test.

| Level | Folder | What goes here | Examples |
|-------|--------|----------------|----------|
| Foundation | `components/ui` | shadcn/ui primitives, generated, restyled by theme tokens only | `Button`, `Slider`, `ToggleGroup`, `Table` |
| 1. Atoms | `components/atoms` | One visual idea, no state, no data | `Wordmark`, `RampLegend`, `Swatch`, `StatFigure` |
| 2. Molecules | `components/molecules` | A few atoms or primitives doing one job | `ProteinPicker`, `CheckpointControl`, `ResidueReadout`, `ErrorNotice` |
| 3. Organisms | `components/organisms` | Sections with behaviour; may use hooks | `Eyepiece` (canvas), `Workbench`, `ResultsPanel`, `SiteHeader` |
| 4. Templates | `components/templates` | Page layout with slots, no content | `WorkbenchTemplate`, `ArticleTemplate` |
| 5. Pages | `app/**/page.tsx` | Routes: choose a template and fill its slots | `/`, `/results`, `/method` |

Supporting code: `lib/` (pure logic: colour ramp, projection and spline maths, formatting, data
sources, the canvas renderer) and `hooks/` (data hooks on SWR, autoplay, reduced motion).

## Testing

Tests live under `tests/` and mirror the levels. Pure logic in `lib/` is tested directly; components
are tested through Testing Library by role and name, which doubles as an accessibility check; the
canvas is replaced by a recording fake because jsdom has none. Coverage thresholds apply to `lib`,
`hooks` and the four component levels (generated `components/ui` is excluded).

## Design notes

The viewer is styled like a histology slide: a dark circular field with a fine graticule, and an
eosin-to-hematoxylin stain ramp. Dark mode follows the system setting. The chain turns slowly by
itself unless the user prefers reduced motion; everything can also be done with the keyboard
(arrow keys rotate, `+`/`-` zoom, the slider steps through checkpoints).
