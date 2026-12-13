"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { startTransition, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  AudioLines,
  ChevronRight,
  CircleHelp,
  FileText,
  GitBranch,
  LayoutDashboard,
  Layers,
  Lock,
  Menu,
  Radio,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  Workflow,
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

const workspaceNav = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/system", label: "System status", icon: Activity },
];

const moduleNav = [
  { href: "/workbench", label: "Incident Workbench", icon: Layers },
  { href: "/pipelines", label: "Pipelines & ETL", icon: GitBranch },
  { href: "/telemetry", label: "Live Telemetry", icon: Radio },
  { href: "/investigations", label: "Investigations & RCA", icon: SearchCheck },
  { href: "/triage", label: "5-Stage Triage", icon: Workflow },
  { href: "/mcp-safety", label: "MCP & AI Safety", icon: ShieldAlert },
  { href: "/recovery", label: "Recovery & Policy", icon: ShieldCheck },
  { href: "/reports", label: "Reports & FinOps", icon: FileText },
  { href: "/evaluations", label: "Failure Evaluations", icon: AlertTriangle },
  { href: "/platform", label: "Security & Infra", icon: Lock },
];

const allNav = [...workspaceNav, ...moduleNav];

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

function NavGroup({
  title,
  items,
  pathname,
  onNavigate,
}: {
  title: string;
  items: typeof workspaceNav;
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <div>
      <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#a5b7ae]">
        {title}
      </p>
      <div className="space-y-1">
        {items.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={pathname === href ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors hover:bg-white/10",
              pathname === href
                ? "bg-[#2d453a] font-medium text-white"
                : "text-[#bfcbc5]",
            )}
          >
            <Icon size={17} aria-hidden="true" />
            <span className="truncate">{label}</span>
            {pathname === href && (
              <ChevronRight
                className="ml-auto shrink-0"
                size={14}
                aria-hidden="true"
              />
            )}
          </Link>
        ))}
      </div>
    </div>
  );
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main navigation" className="mt-8 space-y-6">
      <NavGroup
        title="Workspace"
        items={workspaceNav}
        pathname={pathname}
        onNavigate={onNavigate}
      />
      <NavGroup
        title="Platform modules"
        items={moduleNav}
        pathname={pathname}
        onNavigate={onNavigate}
      />
    </nav>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col overflow-y-auto p-6 text-white">
      <Brand />
      <Navigation onNavigate={onNavigate} />
      <div className="mt-auto pt-8">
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
              Modular monolith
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
    allNav.find((item) => item.href === pathname)?.label ?? "Workspace";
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
                  Navigate between platform workspaces and modules.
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
