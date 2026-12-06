import { useState } from "react";
import { motion } from "framer-motion";
import { RotateCcw } from "lucide-react";
import { useConfig, useModules, useReloadSeed } from "@/lib/queries";
import { API_BASE } from "@/lib/api";
import { useUI } from "@/store/ui";
import { fadeUp, stagger } from "@/lib/motion";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/common/LoadingSkeleton";

function Row({ label, value, testId }: { label: string; value: React.ReactNode; testId?: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line-soft py-3 text-[13px]">
      <span className="text-fg2">{label}</span><span className="num text-right text-fg" data-testid={testId}>{value}</span>
    </div>
  );
}

export default function Settings() {
  const { data: cfg } = useConfig();
  const { data: modules } = useModules();
  const motionPref = useUI((s) => s.motionPref);
  const setMotion = useUI((s) => s.setMotionPref);
  const collapsed = useUI((s) => s.sidebarCollapsed);
  const toggleSidebar = useUI((s) => s.toggleSidebar);
  const reload = useReloadSeed();
  const [confirm, setConfirm] = useState(false);

  return (
    <div>
      <PageHeader eyebrow="Configuration" title="Settings" description="Runtime configuration (non-secret values only), interface preferences and the status of every service boundary." />
      <motion.div variants={stagger(0.06)} initial="hidden" animate="show" className="grid gap-6 lg:grid-cols-2">
        <motion.section variants={fadeUp} className="panel p-6" data-testid="settings-runtime">
          <h2 className="mb-2 text-[15px] font-medium text-fg">Runtime</h2>
          {cfg ? (
            <>
              <Row label="Environment" value={cfg.app_env} />
              <Row label="API version" value={cfg.api_version} testId="settings-api-version" />
              <Row label="API base URL" value={<span className="break-all">{API_BASE}</span>} />
              <Row label="Database" value={`${cfg.database_engine} · ${cfg.database_name}`} />
              <Row label="File storage" value={cfg.storage_backend} />
              <Row label="Upload limit" value={`${cfg.max_upload_mb} MB`} />
              <Row label="Seed" value={`${cfg.seed_version ?? "—"} · seed ${cfg.seed ?? "—"}`} />
              <Row label="API docs" value={<a className="underline decoration-line underline-offset-4 hover:text-white" href={`${API_BASE}/docs`} target="_blank" rel="noreferrer">/api/docs</a>} />
            </>
          ) : <Skeleton className="h-64" />}
        </motion.section>
        <motion.section variants={fadeUp} className="panel p-6" data-testid="settings-preferences">
          <h2 className="mb-2 text-[15px] font-medium text-fg">Interface</h2>
          <div className="flex items-center justify-between gap-4 border-b border-line-soft py-3">
            <div><div className="text-[13px] text-fg">Reduce motion</div><div className="text-[12px] text-muted">Off follows your system setting.</div></div>
            <Switch checked={motionPref === "reduced"} onCheckedChange={(v) => setMotion(v ? "reduced" : "system")} data-testid="settings-reduce-motion-switch" />
          </div>
          <div className="flex items-center justify-between gap-4 border-b border-line-soft py-3">
            <div className="text-[13px] text-fg">Collapsed sidebar</div>
            <Switch checked={collapsed} onCheckedChange={toggleSidebar} data-testid="settings-sidebar-switch" />
          </div>
          <div className="mt-6 rounded-md border border-line bg-surface p-4">
            <div className="text-[13px] text-fg">Reload seeded demo data</div>
            <p className="mt-1 text-[12px] leading-relaxed text-muted">Replaces SYNTHETIC records with the fixed-seed originals. Uploaded datasets are kept.</p>
            <div className="mt-3 flex items-center gap-2">
              {confirm ? (
                <>
                  <Button size="sm" variant="danger" onClick={() => reload.mutate(undefined, { onSettled: () => setConfirm(false) })} disabled={reload.isPending} data-testid="settings-seed-reload-confirm">
                    <RotateCcw /> {reload.isPending ? "Reloading…" : "Confirm reload"}
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>Cancel</Button>
                </>
              ) : <Button size="sm" variant="secondary" onClick={() => setConfirm(true)} data-testid="settings-seed-reload">Reload seed</Button>}
              {reload.isSuccess && <span className="text-[12px] text-ok">Seed reloaded</span>}
            </div>
          </div>
        </motion.section>
        <motion.section variants={fadeUp} className="panel overflow-hidden lg:col-span-2" data-testid="settings-modules">
          <div className="border-b border-line px-6 py-4"><h2 className="text-[15px] font-medium text-fg">Service boundaries</h2></div>
          <ul className="divide-y divide-line-soft">
            {modules?.map((m) => (
              <li key={m.module} className="grid gap-2 px-6 py-3 md:grid-cols-[60px_200px_120px_1fr] md:items-center md:gap-4">
                <span className="num text-[12px] text-muted">P{m.phase}</span>
                <span className="text-[13px] text-fg">{m.title}</span>
                <span><StatusBadge status={m.status} /></span>
                <span className="text-[12.5px] text-fg2">{m.description}</span>
              </li>
            ))}
          </ul>
        </motion.section>
      </motion.div>
    </div>
  );
}
