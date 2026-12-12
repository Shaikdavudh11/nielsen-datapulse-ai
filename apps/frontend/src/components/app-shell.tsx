"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { startTransition, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  AudioLines,
  ChevronRight,
  CircleHelp,
  FileText,
  GitBranch,
  LayoutDashboard,
  Menu,
  SearchCheck,
  ShieldCheck,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

const navigation = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/system", label: "System status", icon: Activity },
];

function Brand() {
  return (
    <Link
      href="/"
      aria-label="DataPulse AI home"
      className="flex items-center gap-3"
    >
      <span className="flex size-10 items-center justify-center rounded-xl bg-[#d4eadf] text-[#194f3d]">
        <AudioLines size={23} aria-hidden="true" />
      </span>
      <span>
        <span className="block text-lg font-semibold tracking-tight">
          DataPulse<span className="ml-1 text-[#a6d5c0]">AI</span>
        </span>
        <span className="block text-[11px] text-[#afbeb7]">
          Nielsen portfolio project
        </span>
      </span>
    </Link>
  );
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main navigation" className="mt-10 space-y-1.5">
      <p className="mb-3 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#a5b7ae]">
        Workspace
      </p>
      {navigation.map(({ href, label, icon: Icon }) => (
        <Link
          key={href}
          href={href}
          onClick={onNavigate}
          aria-current={pathname === href ? "page" : undefined}
          className={cn(
            "flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors hover:bg-white/10",
            pathname === href
              ? "bg-[#2d453a] font-medium text-white"
              : "text-[#bfcbc5]",
          )}
        >
          <Icon size={18} aria-hidden="true" />
          {label}
          {pathname === href && (
            <ChevronRight className="ml-auto" size={14} aria-hidden="true" />
          )}
        </Link>
      ))}
      <p className="px-3 pb-2 pt-8 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#a5b7ae]">
        Visible in overview
      </p>
      {[
        { label: "Pipelines", icon: GitBranch },
        { label: "Investigations", icon: SearchCheck },
        { label: "Recovery", icon: ShieldCheck },
        { label: "Reports", icon: FileText },
      ].map(({ label, icon: Icon }) => (
        <span
          key={label}
          className="flex items-center gap-3 px-3 py-3 text-sm text-[#a5b7ae]"
        >
          <Icon size={18} aria-hidden="true" />
          {label}
          <span className="ml-auto rounded border border-[#4b6055] px-1.5 py-0.5 text-[10px]">
            Live
          </span>
        </span>
      ))}
    </nav>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col p-6 text-white">
      <Brand />
      <Navigation onNavigate={onNavigate} />
      <div className="mt-auto pt-10">
        <div className="rounded-xl border border-[#40584b] p-4">
          <CircleHelp
            size={18}
            className="mb-3 text-[#c2d9cd]"
            aria-hidden="true"
          />
          <p className="text-sm font-medium">Built for reliable data.</p>
          <p className="mt-2 text-xs leading-relaxed text-[#b8c8bf]">
            An independent engineering project. No connection to Nielsen
            systems.
          </p>
        </div>
        <div className="mt-5 flex items-center gap-3 px-1">
          <span className="flex size-8 items-center justify-center rounded-full bg-[#3a5145] text-xs font-semibold">
            LW
          </span>
          <div>
            <p className="text-xs font-medium">Local workspace</p>
            <p className="mt-0.5 text-[11px] text-[#adbbb3]">
              Platform overview
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const current =
    navigation.find((item) => item.href === pathname)?.label ?? "Workspace";
  return (
    <div className="min-h-dvh">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-white px-4 py-3 text-primary focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 bg-[#20392c] lg:block">
        <SidebarContent />
      </aside>
      <div className="min-w-0 lg:pl-64">
        <header className="sticky top-0 z-20 flex h-20 items-center justify-between gap-4 border-b bg-background/95 px-4 backdrop-blur-sm sm:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <Sheet
              open={open}
              onOpenChange={(value) => startTransition(() => setOpen(value))}
            >
              <SheetTrigger asChild>
                <Button
                  variant="outline"
                  size="icon"
                  className="shrink-0 lg:hidden"
                  aria-label="Open navigation"
                >
                  <Menu size={20} />
                </Button>
              </SheetTrigger>
              <SheetContent
                side="left"
                className="w-72 border-0 bg-[#20392c] p-0 text-white"
              >
                <SheetTitle className="sr-only">
                  Workspace navigation
                </SheetTitle>
                <SheetDescription className="sr-only">
                  Navigate between overview and system status.
                </SheetDescription>
                <SidebarContent onNavigate={() => setOpen(false)} />
              </SheetContent>
            </Sheet>
            <span className="hidden text-sm text-muted-foreground sm:inline">
              Workspace
            </span>
            <ChevronRight
              size={14}
              className="hidden text-muted-foreground sm:block"
              aria-hidden="true"
            />
            <span className="truncate text-sm font-medium">{current}</span>
          </div>
          <span className="shrink-0 rounded-md border bg-card px-2.5 py-1.5 text-xs text-muted-foreground">
            Local environment
          </span>
        </header>
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto min-h-[calc(100dvh-10rem)] max-w-[1440px] px-4 py-8 focus:outline-none sm:px-8 sm:py-10 xl:px-12"
        >
          {children}
        </main>
        <footer className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-7 text-xs text-muted-foreground sm:px-8 xl:px-12">
          <span>Nielsen DataPulse AI · Independent portfolio project</span>
          <Link
            href="/system"
            className="inline-flex items-center gap-1.5 hover:text-primary"
          >
            Workspace status
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </footer>
      </div>
    </div>
  );
}
