"use client";

import { createContext, useContext, type ReactNode } from "react";

import type { ViewerDataSource } from "@/lib/types";

const DataSourceContext = createContext<ViewerDataSource | null>(null);

/** Supplies the data source, so components never know whether it is the gateway or a baked file. */
export function DataSourceProvider({ source, children }: { source: ViewerDataSource; children: ReactNode }) {
  return <DataSourceContext.Provider value={source}>{children}</DataSourceContext.Provider>;
}

export function useDataSource(): ViewerDataSource {
  const source = useContext(DataSourceContext);
  if (!source) throw new Error("useDataSource must be used inside a DataSourceProvider.");
  return source;
}
