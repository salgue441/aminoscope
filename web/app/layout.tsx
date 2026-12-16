import type { Metadata } from "next";
import { Public_Sans, Spectral } from "next/font/google";

import { Providers } from "@/components/providers";
import { SiteHeader } from "@/components/organisms/site-header";

import "./globals.css";

const sans = Public_Sans({ variable: "--font-public-sans", subsets: ["latin"] });
const serif = Spectral({ variable: "--font-spectral", subsets: ["latin"], weight: ["400", "500", "600"] });

export const metadata: Metadata = {
  title: { default: "Aminoscope", template: "%s · Aminoscope" },
  description:
    "Watch a small protein language model learn which residues matter, checkpoint by checkpoint, and read how it scores against ProteinGym.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <Providers>
          <a
            href="#main"
            className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-10 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
          >
            Skip to content
          </a>
          <SiteHeader />
          <main id="main" className="flex-1">
            {children}
          </main>
        </Providers>
      </body>
    </html>
  );
}
