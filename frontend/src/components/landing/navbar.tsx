"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Menu, Moon, Sun, X } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { useTheme } from "@/components/providers/theme-provider";
import { Button } from "@/components/ui/button";

const NAV_LINKS = [
  { href: "#showcase", label: "Product" },
  { href: "#capabilities", label: "Capabilities" },
  { href: "#workflow", label: "Research Workflow" },
  { href: "#security", label: "Security" },
  { href: "#philosophy", label: "About" },
];

export function LandingNavbar(): React.JSX.Element {
  const { user, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ${
        scrolled
          ? "border-b border-stone-200/90 bg-[#FAF9F6]/95 shadow-[0_1px_0_rgba(20,21,23,0.04)] backdrop-blur-md dark:border-border dark:bg-background/95"
          : "border-b border-transparent bg-transparent"
      }`}
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-3.5 sm:px-8">
        <Link href={user ? "/overview" : "/"} className="flex items-center gap-2.5">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[#115E3F] font-mono text-xs font-bold tracking-tight text-white">
            FP
          </span>
          <span className="text-base font-semibold tracking-tight text-[#141517] dark:text-foreground">
            FinPilot
          </span>
        </Link>

        <nav aria-label="Landing navigation" className="hidden items-center gap-7 md:flex">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="group relative py-1 text-sm font-medium text-[#4B5058] transition-colors hover:text-[#141517] dark:text-muted-foreground dark:hover:text-foreground"
            >
              <span>{item.label}</span>
              <span className="absolute inset-x-0 bottom-0 h-[1.5px] origin-left scale-x-0 bg-[#115E3F] transition-transform duration-200 group-hover:scale-x-100" />
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            className="text-[#4B5058] hover:text-[#141517] dark:text-muted-foreground dark:hover:text-foreground"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>

          <div className="hidden items-center gap-2 sm:flex">
            {loading ? null : user ? (
              <Link href="/overview">
                <Button size="sm" className="gap-1.5 bg-[#115E3F] text-white hover:bg-[#0D4A31]">
                  Open Workbench
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-[#141517] hover:bg-stone-200/60 dark:text-foreground dark:hover:bg-muted"
                  >
                    Sign In
                  </Button>
                </Link>
                <Link href="/register">
                  <Button size="sm" className="gap-1.5 bg-[#115E3F] text-white hover:bg-[#0D4A31]">
                    Get Started
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </>
            )}
          </div>

          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label="Toggle mobile navigation"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </Button>
        </div>
      </div>

      {mobileOpen ? (
        <div className="border-t border-stone-200 bg-[#FAF9F6] px-5 py-4 dark:border-border dark:bg-background md:hidden">
          <nav aria-label="Mobile navigation" className="flex flex-col space-y-2.5">
            {NAV_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-md px-2 py-1.5 text-sm font-medium text-[#141517] hover:bg-stone-200/60 dark:text-foreground dark:hover:bg-muted"
              >
                {item.label}
              </a>
            ))}
            <div className="flex flex-col gap-2 border-t border-stone-200 pt-3 dark:border-border">
              {user ? (
                <Link href="/overview" onClick={() => setMobileOpen(false)}>
                  <Button className="w-full bg-[#115E3F] text-white hover:bg-[#0D4A31]">
                    Open Workbench
                  </Button>
                </Link>
              ) : (
                <>
                  <Link href="/login" onClick={() => setMobileOpen(false)}>
                    <Button variant="outline" className="w-full">
                      Sign In
                    </Button>
                  </Link>
                  <Link href="/register" onClick={() => setMobileOpen(false)}>
                    <Button className="w-full bg-[#115E3F] text-white hover:bg-[#0D4A31]">
                      Get Started
                    </Button>
                  </Link>
                </>
              )}
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
