"use client";

import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  DollarSign,
  FlaskConical,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

// ─── Types ────────────────────────────────────────────────────────────────────

type MetricsSummary = {
  requests_count: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  ai_calls_count: number;
  ai_errors_count: number;
  ai_error_rate: number;
  total_ai_cost_vnd: number;
  avg_ai_cost_vnd: number;
  total_tokens_in: number;
  total_tokens_out: number;
  guardrail_violations_total: number;
  guardrail_by_layer: { schema_fail: number; url_rejected: number; claim_redacted: number };
  budget_blocked_count: number;
  latest: Array<Record<string, unknown>>;
};

type RuntimeManifest = {
  ai: { enabled: boolean; model: string; agent_max_steps: number; max_cost_vnd_per_call: number };
  prompts: Array<{ name: string; version: string; chars: number }>;
  budget: { month: string; spent_vnd: number; cap_vnd: number; remaining_vnd: number; source: string };
  live_api_enabled: boolean;
};

type EvalRun = {
  ts: string;
  trigger: string;
  model: string;
  tier1: { total: number; passed: number; failed: number; pass_rate: number } | null;
  tier2: { total: number; passed: number; failed: number; pass_rate: number; judge_mean?: number; judge_min?: number; judge_max?: number } | null;
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

async function adminFetch<T>(path: string, token: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(path, { ...opts, headers: { "X-Admin-Token": token, ...(opts?.headers ?? {}) } });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

function fmtTs(iso: string) {
  return iso.slice(0, 19).replace("T", " ") + " UTC";
}

function pct(n: number) {
  return `${(n * 100).toFixed(0)}%`;
}

// ─── Atoms ────────────────────────────────────────────────────────────────────

function SectionTitle({ icon: Icon, children }: { icon: React.ElementType; children: React.ReactNode }) {
  return (
    <h2 className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-[#b83224]">
      <Icon className="h-3.5 w-3.5" />
      {children}
    </h2>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-stone-200 bg-white ${className}`}>{children}</div>;
}

function Pill({ value, ok }: { value: string | number; ok: boolean }) {
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${ok ? "bg-teal-50 text-jade" : "bg-orange-50 text-orange-700"}`}>
      {value}
    </span>
  );
}

// ─── Stat tile ───────────────────────────────────────────────────────────────

function Tile({ icon: Icon, label, primary, secondary, warn = false }: {
  icon: React.ElementType; label: string; primary: string; secondary?: string; warn?: boolean;
}) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-1.5 text-stone-400">
        <Icon className="h-3.5 w-3.5" />
        <span className="text-[10px] font-bold uppercase tracking-widest">{label}</span>
      </div>
      <p className={`mt-2 text-2xl font-bold ${warn ? "text-orange-600" : "text-stone-900"}`}>{primary}</p>
      {secondary && <p className="mt-0.5 text-xs text-stone-500">{secondary}</p>}
    </Card>
  );
}

// ─── Spark bar (mini trend for pass rate) ────────────────────────────────────

function SparkBar({ runs, field }: { runs: EvalRun[]; field: "t1" | "t2_pass" | "judge" }) {
  const values = runs.slice(0, 20).reverse().map(r => {
    if (field === "t1") return r.tier1 ? r.tier1.pass_rate : null;
    if (field === "t2_pass") return r.tier2 ? r.tier2.pass_rate : null;
    if (field === "judge") return r.tier2?.judge_mean ? r.tier2.judge_mean / 5 : null;
    return null;
  });

  return (
    <div className="flex h-8 items-end gap-px">
      {values.map((v, i) => (
        <div key={i} className="flex-1 rounded-sm"
          style={{ height: `${v != null ? Math.max(v * 100, 4) : 0}%`,
                   background: v == null ? "#e5e7eb" : v >= 0.9 ? "#2d9e6b" : v >= 0.7 ? "#f59e0b" : "#ef4444" }} />
      ))}
    </div>
  );
}

// ─── Guardrail bar ────────────────────────────────────────────────────────────

function GBar({ label, count, total }: { label: string; count: number; total: number }) {
  const p = total > 0 ? (count / total) * 100 : 0;
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-stone-500">
        <span>{label}</span>
        <span className="font-mono">{count}</span>
      </div>
      <div className="h-1.5 rounded-full bg-stone-100">
        <div className="h-1.5 rounded-full bg-[#b83224]" style={{ width: `${Math.max(p, count > 0 ? 3 : 0)}%` }} />
      </div>
    </div>
  );
}

// ─── Eval row ─────────────────────────────────────────────────────────────────

function EvalRow({ run, i }: { run: EvalRun; i: number }) {
  const t1 = run.tier1;
  const t2 = run.tier2;
  const ok1 = t1?.failed === 0;
  const ok2 = !t2 || t2.failed === 0;
  const allOk = ok1 && ok2;

  return (
    <tr className={`border-b border-stone-100 text-sm transition-colors ${i === 0 ? "bg-teal-50/30" : "hover:bg-stone-50"}`}>
      <td className="px-4 py-2.5">
        {allOk
          ? <CheckCircle2 className="h-4 w-4 text-jade" />
          : <AlertTriangle className="h-4 w-4 text-orange-500" />}
      </td>
      <td className="px-4 py-2.5 font-mono text-xs text-stone-500">{fmtTs(run.ts)}</td>
      <td className="px-4 py-2.5">
        <span className="rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-600">{run.trigger}</span>
      </td>
      {/* Tier 1 */}
      <td className="px-4 py-2.5">
        {t1 ? (
          <div className="flex items-center gap-2">
            <Pill value={`${t1.passed}/${t1.total}`} ok={ok1} />
            <span className="text-xs text-stone-400 font-mono">{pct(t1.pass_rate)}</span>
          </div>
        ) : <span className="text-xs text-stone-300">—</span>}
      </td>
      {/* Tier 2 */}
      <td className="px-4 py-2.5">
        {t2 ? (
          <div className="flex items-center gap-2">
            <Pill value={`${t2.passed}/${t2.total}`} ok={ok2} />
            <span className="text-xs text-stone-400 font-mono">{pct(t2.pass_rate)}</span>
          </div>
        ) : <span className="text-xs text-stone-300">no LLM</span>}
      </td>
      {/* Judge */}
      <td className="px-4 py-2.5">
        {t2?.judge_mean != null ? (
          <div className="flex items-center gap-1.5">
            <div className="h-2 w-16 rounded-full bg-stone-100">
              <div className="h-2 rounded-full bg-jade" style={{ width: `${(t2.judge_mean / 5) * 100}%` }} />
            </div>
            <span className={`font-mono text-xs font-semibold ${t2.judge_mean >= 4 ? "text-jade" : "text-orange-600"}`}>
              {t2.judge_mean.toFixed(2)}
            </span>
          </div>
        ) : <span className="text-xs text-stone-300">—</span>}
      </td>
      <td className="px-4 py-2.5 font-mono text-xs text-stone-400">
        {run.model ? run.model.split("/").pop() ?? run.model : "—"}
      </td>
    </tr>
  );
}

// ─── Main ─────────────────────────────────────────────────────────────────────

export default function MonitorPage() {
  const [token, setToken]       = useState("");
  const [metrics, setMetrics]   = useState<MetricsSummary | null>(null);
  const [manifest, setManifest] = useState<RuntimeManifest | null>(null);
  const [history, setHistory]   = useState<EvalRun[]>([]);
  const [events, setEvents]     = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading]   = useState(false);
  const [evalRunning, setEvalRunning] = useState(false);
  const [evalMsg, setEvalMsg]   = useState<string | null>(null);
  const [error, setError]       = useState<string | null>(null);
  const [showEvents, setShowEvents] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);   // ON by default
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const load = useCallback(async () => {
    if (!token) { setError("Nhập Admin Token để xem dữ liệu"); return; }
    setLoading(true); setError(null);
    try {
      const [m, mf, h] = await Promise.all([
        adminFetch<MetricsSummary>("/api/metrics/summary", token),
        adminFetch<RuntimeManifest>("/api/runtime/manifest", token),
        adminFetch<{ runs: EvalRun[] }>("/api/admin/eval-history?limit=30", token),
      ]);
      setMetrics(m);
      setManifest(mf);
      setHistory(h.runs ?? []);
      setEvents([...(m.latest ?? [])].reverse().slice(0, 20));
      setLastUpdated(new Date());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Lỗi kết nối");
    } finally {
      setLoading(false);
    }
  }, [token]);

  const runEvals = useCallback(async (tier: 1 | 2) => {
    if (!token || evalRunning) return;
    setEvalRunning(true);
    setEvalMsg(tier === 1 ? "Đang chạy Tier 1 guardrail evals (~2s)..." : "Đang chạy Tier 1 + 2 + judge (~90s)...");
    try {
      const r = await adminFetch<{ tier1: EvalRun["tier1"]; tier2: EvalRun["tier2"]; all_pass: boolean; ts: string }>(
        `/api/admin/run-evals?tier=${tier}`, token, { method: "POST" }
      );
      setEvalMsg(r.all_pass ? `✓ ALL PASS — ${fmtTs(r.ts)}` : `⚠ Có failures — ${fmtTs(r.ts)}`);
      await load();
    } catch (e) {
      setEvalMsg(`Lỗi: ${e instanceof Error ? e.message : "unknown"}`);
    } finally {
      setEvalRunning(false);
    }
  }, [token, evalRunning, load]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(load, 30_000);
    return () => clearInterval(id);
  }, [autoRefresh, load]);

  useEffect(() => {
    const saved = window.sessionStorage.getItem("aboard_admin_token") || "";
    setToken(saved);
  }, []);

  useEffect(() => {
    if (!token) return;
    window.sessionStorage.setItem("aboard_admin_token", token);
    load().catch(() => {});
  }, [token, load]);

  const latest = history[0];
  const budgetPct = manifest?.budget
    ? Math.round((manifest.budget.spent_vnd / manifest.budget.cap_vnd) * 100)
    : 0;
  const hasT2History = history.some(r => r.tier2 != null);

  return (
    <main className="min-h-screen bg-[#f4eee6] text-stone-800">
      {/* Header */}
      <header className="border-b border-red-900/20 bg-[#b83224] text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-4 lg:px-8">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-widest text-red-200">Aboard · Admin</p>
            <h1 className="text-xl font-bold">Monitoring</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input type="password" placeholder="Admin token"
              value={token} onChange={e => setToken(e.target.value)}
              className="h-8 rounded-lg border border-red-400/30 bg-white/10 px-3 text-sm text-white placeholder-red-200 focus:outline-none focus:ring-1 focus:ring-white/30" />
            <label className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-red-400/30 px-2.5 py-1 text-xs text-red-100">
              <input type="checkbox" className="accent-white" checked={autoRefresh}
                onChange={e => setAutoRefresh(e.target.checked)} />
              Auto 30s
            </label>
            {lastUpdated && (
              <span className="text-[11px] text-red-200">
                {autoRefresh && <span className="mr-1 inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-green-400" />}
                {lastUpdated.toLocaleTimeString("vi-VN")}
              </span>
            )}
            <button onClick={load} disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-white/15 px-3 py-1.5 text-sm font-medium hover:bg-white/25 disabled:opacity-50">
              {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              Tải lại
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl grid gap-5 px-4 py-5 lg:px-8">

        {error && (
          <div className="rounded-xl border border-orange-200 bg-orange-50 px-4 py-3 text-sm text-orange-800">
            ⚠ {error}
          </div>
        )}

        {/* ── Eval Status banner ─────────────────────────────────── */}
        <Card className={`p-4 ${latest
          ? (latest.tier1?.failed === 0 && (!latest.tier2 || latest.tier2.failed === 0)
              ? "border-teal-200 bg-teal-50" : "border-orange-200 bg-orange-50")
          : ""}`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Left: status */}
            <div className="flex items-center gap-3">
              {latest
                ? (latest.tier1?.failed === 0 && (!latest.tier2 || latest.tier2.failed === 0)
                  ? <CheckCircle2 className="h-6 w-6 shrink-0 text-jade" />
                  : <AlertTriangle className="h-6 w-6 shrink-0 text-orange-500" />)
                : <FlaskConical className="h-6 w-6 shrink-0 text-stone-400" />}
              <div>
                <p className="font-semibold text-stone-800">
                  {latest
                    ? (latest.tier1?.failed === 0 && (!latest.tier2 || latest.tier2.failed === 0)
                      ? "Eval ALL PASS" : "Eval có failures")
                    : "Chưa có eval nào"}
                </p>
                <p className="text-xs text-stone-500">
                  {latest
                    ? `${fmtTs(latest.ts)} · ${latest.trigger} · ${latest.model}`
                    : "Bấm nút bên phải để chạy eval ngay"}
                </p>
              </div>
            </div>
            {/* Center: scores */}
            {latest && (
              <div className="flex flex-wrap gap-4 font-mono text-sm">
                {latest.tier1 && (
                  <div className="text-center">
                    <p className="text-[10px] uppercase text-stone-400">Tier 1</p>
                    <p className={`font-bold ${latest.tier1.failed === 0 ? "text-jade" : "text-orange-600"}`}>
                      {latest.tier1.passed}/{latest.tier1.total}
                    </p>
                  </div>
                )}
                {latest.tier2 && (
                  <div className="text-center">
                    <p className="text-[10px] uppercase text-stone-400">Tier 2</p>
                    <p className={`font-bold ${latest.tier2.failed === 0 ? "text-jade" : "text-orange-600"}`}>
                      {latest.tier2.passed}/{latest.tier2.total}
                    </p>
                  </div>
                )}
                {latest.tier2?.judge_mean != null && (
                  <div className="text-center">
                    <p className="text-[10px] uppercase text-stone-400">Judge</p>
                    <p className="font-bold text-jade">{latest.tier2.judge_mean.toFixed(2)}/5</p>
                  </div>
                )}
              </div>
            )}
            {/* Right: run buttons */}
            <div className="flex flex-wrap items-center gap-2">
              {evalMsg && (
                <span className={`text-xs ${evalMsg.startsWith("✓") ? "text-jade" : evalMsg.startsWith("⚠") ? "text-orange-600" : "text-stone-500"}`}>
                  {evalMsg}
                </span>
              )}
              <button onClick={() => runEvals(1)} disabled={evalRunning || !token}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#b83224] px-3 py-1.5 text-sm font-semibold text-white hover:bg-[#9f261a] disabled:opacity-50">
                {evalRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FlaskConical className="h-3.5 w-3.5" />}
                Chạy Tier 1
              </button>
              <button onClick={() => runEvals(2)} disabled={evalRunning || !token}
                className="inline-flex items-center gap-1.5 rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm font-medium text-stone-700 hover:bg-stone-50 disabled:opacity-50">
                {evalRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FlaskConical className="h-3.5 w-3.5" />}
                + Judge (~90s)
              </button>
            </div>
          </div>
        </Card>

        {/* ── Eval trend sparklines ─────────────────────────────────── */}
        {history.length > 1 && (
          <div className="grid gap-3 sm:grid-cols-3">
            {[
              { label: "Tier 1 pass rate", field: "t1" as const, last: latest?.tier1 ? pct(latest.tier1.pass_rate) : "—" },
              { label: "Tier 2 pass rate", field: "t2_pass" as const, last: latest?.tier2 ? pct(latest.tier2.pass_rate) : "n/a" },
              { label: "Judge mean / 5.0", field: "judge" as const, last: latest?.tier2?.judge_mean != null ? latest.tier2.judge_mean.toFixed(2) : "n/a" },
            ].map(({ label, field, last }) => (
              <Card key={label} className="p-3">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs text-stone-500">{label}</span>
                  <span className="font-mono text-sm font-bold text-stone-800">{last}</span>
                </div>
                <SparkBar runs={history} field={field} />
                <p className="mt-1 text-[10px] text-stone-400">{history.length} runs · xanh ≥90% · vàng ≥70% · đỏ &lt;70%</p>
              </Card>
            ))}
          </div>
        )}

        {/* ── HTTP & AI ─────────────────────────────────────────────── */}
        {metrics && (
          <section className="grid gap-3">
            <SectionTitle icon={Activity}>HTTP &amp; AI</SectionTitle>
            <p className="text-xs text-stone-400">
            Dữ liệu thật từ người dùng — cập nhật mỗi lần có request mới, hiển thị 2.000 events gần nhất.
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Tile icon={Zap} label="Requests" primary={String(metrics.requests_count)}
                secondary={`p95 ${metrics.p95_latency_ms}ms · avg ${metrics.avg_latency_ms}ms`} />
              <Tile icon={Cpu} label="AI Calls" primary={String(metrics.ai_calls_count)}
                secondary={`${metrics.ai_errors_count} error (${(metrics.ai_error_rate * 100).toFixed(1)}%)`}
                warn={metrics.ai_error_rate > 0.05} />
              <Tile icon={DollarSign} label="AI Cost" primary={`${(metrics.total_ai_cost_vnd / 1000).toFixed(1)}k VND`}
                secondary={`avg/call ${metrics.avg_ai_cost_vnd} VND`} />
              <Tile icon={Database} label="Tokens"
                primary={`${Math.round((metrics.total_tokens_in + metrics.total_tokens_out) / 1000)}k`}
                secondary={`in ${Math.round(metrics.total_tokens_in / 1000)}k · out ${Math.round(metrics.total_tokens_out / 1000)}k`} />
            </div>
          </section>
        )}

        {/* ── Guardrail + Runtime ─────────────────────────────────── */}
        <div className="grid gap-3 lg:grid-cols-2">
          {metrics && (
            <section className="grid gap-3">
              <SectionTitle icon={ShieldCheck}>Guardrail Triggers</SectionTitle>
              <Card className="p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-sm font-medium">Total violations</span>
                  <Pill value={metrics.guardrail_violations_total} ok={metrics.guardrail_violations_total === 0} />
                </div>
                {metrics.guardrail_violations_total > 0 ? (
                  <div className="grid gap-2.5">
                    <GBar label="Schema invalid" count={metrics.guardrail_by_layer.schema_fail} total={metrics.guardrail_violations_total} />
                    <GBar label="URL rejected" count={metrics.guardrail_by_layer.url_rejected} total={metrics.guardrail_violations_total} />
                    <GBar label="Claim redacted" count={metrics.guardrail_by_layer.claim_redacted} total={metrics.guardrail_violations_total} />
                  </div>
                ) : (
                  <p className="text-sm text-jade">Không có violation trong window hiện tại ✓</p>
                )}
                {metrics.budget_blocked_count > 0 && (
                  <p className="mt-3 rounded-lg bg-orange-50 px-3 py-2 text-xs text-orange-700">
                    ⚠ Budget blocked {metrics.budget_blocked_count} lần
                  </p>
                )}
              </Card>
            </section>
          )}

          {manifest && (
            <section className="grid gap-3">
              <SectionTitle icon={Cpu}>Runtime</SectionTitle>
              <Card className="p-4 grid gap-3">
                {/* Model + flags */}
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-[10px] font-bold uppercase text-stone-400">Model</p>
                    <p className="mt-0.5 font-semibold">{manifest.ai.model}</p>
                    <p className="text-xs text-stone-500">max {manifest.ai.agent_max_steps} steps · cap {manifest.ai.max_cost_vnd_per_call}₫/call</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Pill value={manifest.ai.enabled ? "AI ON" : "AI OFF"} ok={manifest.ai.enabled} />
                    <Pill value={manifest.live_api_enabled ? "Live data" : "No live data"} ok={manifest.live_api_enabled} />
                  </div>
                </div>
                {/* Budget bar */}
                <div>
                  <div className="mb-1 flex justify-between text-xs text-stone-500">
                    <span>Budget {manifest.budget.month}</span>
                    <span className="font-mono">{Math.round(manifest.budget.spent_vnd / 1000)}k / {Math.round(manifest.budget.cap_vnd / 1000)}k VND ({budgetPct}%)</span>
                  </div>
                  <div className="h-2 rounded-full bg-stone-100">
                    <div className={`h-2 rounded-full transition-all ${budgetPct >= 80 ? "bg-orange-500" : "bg-jade"}`}
                      style={{ width: `${Math.min(budgetPct, 100)}%` }} />
                  </div>
                  <p className="mt-0.5 text-[10px] text-stone-400">{Math.round(manifest.budget.remaining_vnd / 1000)}k VND remaining ({manifest.budget.source})</p>
                </div>
                {/* Prompt versions */}
                <div className="grid gap-1">
                  {manifest.prompts.map(p => (
                    <div key={`${p.name}-${p.version}`} className="flex items-center justify-between text-xs">
                      <span className="text-stone-500">{p.name}</span>
                      <span className="rounded bg-stone-100 px-2 py-0.5 font-mono">{p.version} · {p.chars}c</span>
                    </div>
                  ))}
                </div>
              </Card>
            </section>
          )}
        </div>

        {/* ── Eval history table ────────────────────────────────────── */}
        <section className="grid gap-3">
          <SectionTitle icon={FlaskConical}>Eval History ({history.length} runs)</SectionTitle>
          {history.length === 0 ? (
            <Card className="p-8 text-center text-sm text-stone-500">
              Bấm <strong>Chạy Tier 1</strong> ở trên để tạo lần chạy đầu tiên.
            </Card>
          ) : (
            <Card className="overflow-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-stone-200 bg-stone-50 text-left text-[10px] font-bold uppercase tracking-widest text-stone-400">
                    <th className="px-4 py-3 w-8"></th>
                    <th className="px-4 py-3">Thời gian (UTC)</th>
                    <th className="px-4 py-3">Trigger</th>
                    <th className="px-4 py-3">Tier 1 · Guardrail</th>
                    <th className="px-4 py-3">Tier 2 · LLM Quality</th>
                    <th className="px-4 py-3">Judge / 5.0</th>
                    <th className="px-4 py-3">Model</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((run, i) => <EvalRow key={run.ts + i} run={run} i={i} />)}
                </tbody>
              </table>
            </Card>
          )}
        </section>

        {/* ── Recent Events ─────────────────────────────────────────── */}
        {events.length > 0 && (
          <section className="grid gap-3">
            <div className="flex items-center justify-between">
              <SectionTitle icon={Activity}>Recent Events</SectionTitle>
              <button onClick={() => setShowEvents(v => !v)}
                className="inline-flex items-center gap-1 rounded-lg border border-stone-200 bg-white px-2.5 py-1 text-xs text-stone-600 hover:bg-stone-50">
                {showEvents ? <><ChevronUp className="h-3 w-3" /> Ẩn</> : <><ChevronDown className="h-3 w-3" /> Hiện {events.length} events</>}
              </button>
            </div>
            {showEvents && (
              <Card className="overflow-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-stone-200 bg-stone-50 text-left text-[10px] font-bold uppercase text-stone-400">
                      <th className="px-4 py-2">Time</th>
                      <th className="px-4 py-2">Type</th>
                      <th className="px-4 py-2">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100">
                    {events.map((ev, i) => {
                      const ts   = String(ev.created_at ?? "").slice(11, 19);
                      const type = String(ev.event_type ?? "unknown");
                      const isErr = type.includes("error") || type.includes("violation");
                      const parts = [
                        ev.method && ev.path && `${ev.method} ${ev.path}`,
                        ev.status_code && `→ ${ev.status_code}`,
                        ev.latency_ms && `${ev.latency_ms}ms`,
                        ev.model && String(ev.model).split("/").pop(),
                        ev.cost_vnd && `${ev.cost_vnd}₫`,
                        ev.agent && `agent:${ev.agent}`,
                        ev.issues && `issues:${(ev.issues as string[]).length}`,
                      ].filter(Boolean).join(" · ");
                      return (
                        <tr key={i} className={isErr ? "bg-orange-50/60" : ""}>
                          <td className="px-4 py-1.5 font-mono text-stone-400">{ts}</td>
                          <td className="px-4 py-1.5">
                            <span className={`rounded px-1.5 py-0.5 font-medium ${
                              type === "ai_call"       ? "bg-blue-50 text-blue-700"
                              : type === "http_request"? "bg-stone-100 text-stone-600"
                              : isErr                  ? "bg-orange-100 text-orange-700"
                              : "bg-teal-50 text-jade"}`}>
                              {type}
                            </span>
                          </td>
                          <td className="px-4 py-1.5 text-stone-500">{parts || "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </Card>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
