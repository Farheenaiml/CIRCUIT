import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, ArrowUpRight, FileCheck2, FlaskConical, GitBranch, History, Scale, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/layout/Sidebar";
import { Waveform } from "@/components/landing/Waveform";
import { LandingPreview } from "@/components/landing/LandingPreview";
import { useDashboard } from "@/lib/queries";
import { fadeUp, stagger, ease } from "@/lib/motion";

const STEPS = [
  { n: "01", title: "Record", body: "Ingest sensor telemetry, alarm journals, work orders and operator notes into versioned, hashed datasets.", phase: "Phase 1–2" },
  { n: "02", title: "Detect", body: "Locate abnormal intervals against a normal reference window, channel by channel.", phase: "Phase 3" },
  { n: "03", title: "Connect", body: "Map every observation to candidate causes as supporting or contradicting evidence.", phase: "Phase 4" },
  { n: "04", title: "Argue", body: "Rank causes, challenge them adversarially, test counterfactuals and seal each step in a ledger.", phase: "Phase 5–7" },
];

const CAPS = [
  { icon: GitBranch, title: "Evidence graph", body: "Hypotheses and observations linked with explicit polarity — never a black-box score.", phase: "Foundation live" },
  { icon: Scale, title: "Adversarial review", body: "Prosecutor, defender and judge agents argue each cause against the record.", phase: "Phase 5" },
  { icon: FlaskConical, title: "Counterfactuals", body: "Would the trip still happen if this cause were removed? Test it.", phase: "Phase 6" },
  { icon: History, title: "Incident replay", body: "Scrub through the failure with sensors, events and reasoning in sync.", phase: "Phase 7" },
  { icon: ShieldCheck, title: "Evidence ledger", body: "Append-only, hash-chained record of every reasoning action.", phase: "Phase 7" },
  { icon: FileCheck2, title: "Auditable reports", body: "Reports that cite evidence IDs and content hashes, not opinions.", phase: "Phase 8" },
];

function LandingNav({ launchTo }: { launchTo: string }) {
  return (
    <header className="absolute inset-x-0 top-0 z-30">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-6 lg:px-12">
        <Logo />
        <nav className="hidden items-center gap-8 text-[13px] text-fg2 md:flex" aria-label="Landing">
          <a href="#workflow" className="hover:text-fg">Workflow</a>
          <a href="#preview" className="hover:text-fg">Live case</a>
          <a href="#capabilities" className="hover:text-fg">Capabilities</a>
        </nav>
        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="sm"><Link to="/dashboard" data-testid="landing-nav-dashboard">Dashboard</Link></Button>
          <Button asChild variant="primary" size="sm"><Link to={launchTo} data-testid="landing-nav-launch">Launch</Link></Button>
        </div>
      </div>
    </header>
  );
}

function Hero({ launchTo }: { launchTo: string }) {
  const reduced = useReducedMotion();
  return (
    <section className="noise relative flex min-h-[94vh] items-end overflow-hidden border-b border-line pb-16 pt-28">
      <motion.div
        className="absolute inset-y-0 right-0 w-full lg:w-[68%]"
        initial={{ clipPath: reduced ? "inset(0 0 0 0)" : "inset(0 0 0 100%)", scale: 1.06 }}
        animate={{ clipPath: "inset(0 0 0 0%)", scale: 1 }}
        transition={{ duration: 1.6, ease }}
      >
        <img src="/images/hero.jpg" alt="Turbine hall with heavy rotating machinery" className="mono-img h-full w-full object-cover" data-testid="landing-hero-image" />
        <div className="absolute inset-0 bg-gradient-to-r from-bg via-bg/70 to-bg/10" />
        <div className="absolute inset-0 bg-gradient-to-t from-bg via-transparent to-bg/60" />
      </motion.div>
      <div className="tech-grid absolute inset-0 animate-grid-pan opacity-70 [mask-image:linear-gradient(to_bottom,black,transparent_85%)]" />

      <div className="relative z-10 mx-auto w-full max-w-[1440px] px-6 lg:px-12">
        <motion.div variants={stagger(0.09, 0.3)} initial="hidden" animate="show" className="max-w-4xl">
          <motion.div variants={fadeUp} className="eyebrow flex items-center gap-3">
            <span className="h-px w-8 bg-muted" /> v2.0 · The Flight Recorder for Machine Downtime
          </motion.div>
          <motion.h1 variants={fadeUp} className="mt-6 font-mono text-[clamp(64px,11vw,168px)] font-semibold leading-[0.88] tracking-[-0.04em] text-fg" data-testid="landing-hero-title">
            CIRCUIT
          </motion.h1>
          <motion.p variants={fadeUp} className="mt-8 max-w-2xl text-3xl font-medium leading-tight tracking-tight text-fg sm:text-4xl lg:text-[44px]">
            Industrial failures leave evidence. <span className="text-fg2">We connect it.</span>
          </motion.p>
          <motion.p variants={fadeUp} className="mt-6 max-w-xl text-base leading-relaxed text-fg2 sm:text-lg">
            Other tools give you an answer. CIRCUIT gives you an argument you can audit — every cause traced to sensor windows,
            work orders and inspection findings, each with a content hash.
          </motion.p>
          <motion.div variants={fadeUp} className="mt-10 flex flex-wrap items-center gap-3">
            <Button asChild size="lg" variant="primary" className="group">
              <Link to={launchTo} data-testid="landing-launch-investigation-button">
                Launch Investigation <ArrowRight className="transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
            </Button>
            <Button asChild size="lg" variant="secondary">
              <Link to="/dashboard" data-testid="landing-open-dashboard-button">Open command center</Link>
            </Button>
          </motion.div>
        </motion.div>
      </div>
      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-40 text-fg/40">
        <Waveform className="absolute inset-x-0 bottom-10 h-24 w-full" seed={1} />
        <Waveform className="absolute inset-x-0 bottom-4 h-20 w-full text-amber/40" seed={3.4} delay={0.9} />
      </div>
    </section>
  );
}

function Workflow() {
  return (
    <section id="workflow" className="border-b border-line">
      <div className="mx-auto max-w-[1440px] px-6 py-24 lg:px-12 lg:py-32">
        <div className="grid gap-12 lg:grid-cols-[1fr_2fr]">
          <div>
            <div className="eyebrow">Investigation workflow</div>
            <h2 className="mt-4 text-3xl font-semibold tracking-tight text-fg sm:text-4xl">From trip to defensible root cause.</h2>
            <p className="mt-4 max-w-sm text-[15px] leading-relaxed text-fg2">Four stages, each leaving a trace that an engineer, an auditor or an insurer can follow back to the raw record.</p>
          </div>
          <motion.ol variants={stagger(0.1)} initial="hidden" whileInView="show" viewport={{ once: true, margin: "-80px" }} className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2">
            {STEPS.map((s) => (
              <motion.li key={s.n} variants={fadeUp} className="group bg-bg p-8 transition-colors hover:bg-surface">
                <div className="flex items-center justify-between">
                  <span className="num text-[13px] text-muted">{s.n}</span>
                  <span className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-muted">{s.phase}</span>
                </div>
                <h3 className="mt-10 text-2xl font-semibold tracking-tight text-fg">{s.title}</h3>
                <p className="mt-3 text-[14px] leading-relaxed text-fg2">{s.body}</p>
              </motion.li>
            ))}
          </motion.ol>
        </div>
      </div>
    </section>
  );
}

function Capabilities() {
  return (
    <section id="capabilities" className="border-b border-line">
      <div className="relative h-[46vh] min-h-[320px] overflow-hidden border-b border-line">
        <img src="/images/piping.jpg" alt="Industrial process piping" loading="lazy" className="mono-img h-full w-full object-cover" />
        <div className="absolute inset-0 bg-bg/60" />
        <div className="absolute inset-0 mx-auto flex max-w-[1440px] items-end px-6 pb-12 lg:px-12">
          <p className="max-w-3xl text-3xl font-medium leading-tight tracking-tight text-fg sm:text-[40px]">
            “An answer is a claim. <span className="text-fg2">An argument is a chain of evidence you can check.”</span>
          </p>
        </div>
      </div>
      <div className="mx-auto max-w-[1440px] px-6 py-24 lg:px-12">
        <div className="eyebrow">Capabilities</div>
        <motion.div variants={stagger(0.06)} initial="hidden" whileInView="show" viewport={{ once: true, margin: "-60px" }} className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CAPS.map((c) => (
            <motion.div key={c.title} variants={fadeUp} className="panel hover-lift p-6">
              <div className="flex items-center justify-between">
                <c.icon className="h-5 w-5 text-fg2" />
                <span className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-muted">{c.phase}</span>
              </div>
              <h3 className="mt-8 text-lg font-semibold text-fg">{c.title}</h3>
              <p className="mt-2 text-[13.5px] leading-relaxed text-fg2">{c.body}</p>
            </motion.div>
          ))}
        </motion.div>
      </div>
    </section>
  );
}

export default function Landing() {
  const { data } = useDashboard();
  const launchTo = data?.featured_case_id ? `/investigations/${data.featured_case_id}` : "/investigations";
  return (
    <div className="min-h-screen bg-bg text-fg">
      <LandingNav launchTo={launchTo} />
      <main>
        <Hero launchTo={launchTo} />
        <Workflow />
        <LandingPreview caseId={data?.featured_case_id ?? null} />
        <Capabilities />
        <section className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-6 px-6 py-20 lg:px-12">
          <h2 className="text-2xl font-semibold tracking-tight text-fg sm:text-3xl">Open the seeded compressor case.</h2>
          <Button asChild size="lg" variant="primary"><Link to={launchTo} data-testid="landing-footer-launch">Launch Investigation <ArrowUpRight /></Link></Button>
        </section>
      </main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-4 px-6 py-8 text-[12px] text-muted lg:px-12">
          <Logo />
          <span>Phase 1 foundation · All case data shown is SYNTHETIC demonstration data.</span>
          <span>Photography: Unsplash (Unsplash License)</span>
        </div>
      </footer>
    </div>
  );
}
