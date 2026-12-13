import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import type { ReactNode } from "react";
import { Toaster } from "sonner";

import { AuthProvider } from "@/components/auth/auth-provider";
import { QueryProvider } from "@/components/providers/query-provider";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { env } from "@/lib/env";

import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: `${env.NEXT_PUBLIC_APP_NAME} — Multi-Agent Financial Intelligence`,
    template: `%s | ${env.NEXT_PUBLIC_APP_NAME}`,
  },
  description:
    "Research companies, understand markets, evaluate portfolios and uncover financial insights through an evidence-grounded, multi-agent intelligence platform.",
  openGraph: {
    title: `${env.NEXT_PUBLIC_APP_NAME} — Multi-Agent Financial Intelligence`,
    description:
      "Evidence-grounded multi-agent financial research, deterministic calculations, and auditable report delivery.",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: `${env.NEXT_PUBLIC_APP_NAME} — Multi-Agent Financial Intelligence`,
    description: "Evidence-grounded multi-agent financial research and decision-support platform.",
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>): React.JSX.Element {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <body className="min-h-screen bg-background font-sans text-foreground antialiased">
        <ThemeProvider>
          <QueryProvider>
            <AuthProvider>
              {children}
              <Toaster richColors position="bottom-right" closeButton />
            </AuthProvider>
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
