import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Command } from "cmdk";
import { Boxes, CornerDownLeft, FileText, FlaskConical, FolderSearch, LayoutDashboard, Settings, UploadCloud, Home } from "lucide-react";
import { useAssets, useCases } from "@/lib/queries";
import { useUI } from "@/store/ui";

const PAGES = [
  { to: "/", label: "Landing page", icon: Home },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/assets", label: "Asset registry", icon: Boxes },
  { to: "/upload", label: "Upload dataset", icon: UploadCloud },
  { to: "/investigations", label: "Investigations", icon: FolderSearch },
  { to: "/benchmark", label: "Fault Injection Lab", icon: FlaskConical },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: Settings },
];

const itemCls = "flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 text-[13px] text-fg2 data-[selected=true]:bg-elevated data-[selected=true]:text-fg";
const groupCls = "[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1.5 [&_[cmdk-group-heading]]:pt-3";

export function CommandPalette() {
  const open = useUI((s) => s.commandOpen);
  const setOpen = useUI((s) => s.setCommandOpen);
  const navigate = useNavigate();
  const { data: assets } = useAssets();
  const { data: cases } = useCases();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen(!useUI.getState().commandOpen);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setOpen]);

  const go = (to: string) => { setOpen(false); navigate(to); };

  return (
    <Command.Dialog
      open={open}
      onOpenChange={setOpen}
      label="Command palette"
      overlayClassName="fixed inset-0 z-50 bg-black/60 animate-in fade-in-0"
      contentClassName="fixed left-1/2 top-[18%] z-50 w-[92vw] max-w-[620px] -translate-x-1/2 overflow-hidden rounded-lg border border-line bg-surface shadow-2xl shadow-black/50 animate-in fade-in-0 zoom-in-95"
    >
      <Command.Input
        data-testid="command-palette-input"
        placeholder="Search assets, investigations, pages…"
        className="h-12 w-full border-b border-line bg-transparent px-4 text-[14px] text-fg outline-none placeholder:text-muted"
      />
      <Command.List className="max-h-[380px] overflow-y-auto p-2">
        <Command.Empty className="px-3 py-8 text-center text-[13px] text-muted">No results.</Command.Empty>
        <Command.Group heading="Pages" className={groupCls}>
          {PAGES.map((p) => (
            <Command.Item key={p.to} value={`page ${p.label}`} onSelect={() => go(p.to)} className={itemCls} data-testid={`cmd-page-${p.to.slice(1) || "home"}`}>
              <p.icon className="h-4 w-4" />{p.label}
            </Command.Item>
          ))}
        </Command.Group>
        <Command.Group heading="Investigations" className={groupCls}>
          {cases?.items.map((c) => (
            <Command.Item key={c.id} value={`case ${c.id} ${c.title}`} onSelect={() => go(`/investigations/${c.id}`)} className={itemCls} data-testid={`cmd-case-${c.id}`}>
              <FolderSearch className="h-4 w-4" /><span className="num text-[11px] text-muted">{c.id}</span>{c.title}
            </Command.Item>
          ))}
        </Command.Group>
        <Command.Group heading="Assets" className={groupCls}>
          {assets?.items.map((a) => (
            <Command.Item key={a.id} value={`asset ${a.tag} ${a.name}`} onSelect={() => go(`/assets/${a.id}`)} className={itemCls} data-testid={`cmd-asset-${a.id}`}>
              <Boxes className="h-4 w-4" /><span className="num text-[11px] text-muted">{a.tag}</span>{a.name}
            </Command.Item>
          ))}
        </Command.Group>
      </Command.List>
      <div className="flex items-center justify-end gap-2 border-t border-line px-3 py-2 font-mono text-[10.5px] text-muted">
        <CornerDownLeft className="h-3 w-3" /> select · esc close
      </div>
    </Command.Dialog>
  );
}
