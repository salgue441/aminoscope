"use client";

import type { ReactNode } from "react";

import { TooltipProvider } from "@/components/ui/tooltip";
import { DEFAULT_SOURCE } from "@/lib/default-source";
import { DataSourceProvider } from "@/lib/data-source-context";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <DataSourceProvider source={DEFAULT_SOURCE}>
      <TooltipProvider>{children}</TooltipProvider>
    </DataSourceProvider>
  );
}
