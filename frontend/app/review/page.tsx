"use client";

import { Check, RefreshCw, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { getReviewQueue, ReviewItem, updateReview } from "@/lib/api";

export default function ReviewPage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [status, setStatus] = useState("Đang tải hàng đợi duyệt...");
  const [busyId, setBusyId] = useState<string>();
  const [adminToken, setAdminToken] = useState("");

  const load = useCallback(async () => {
    if (!adminToken) {
      setStatus("Cần token quản trị");
      return;
    }
    setStatus("Đang tải hàng đợi duyệt...");
    const result = await getReviewQueue(adminToken);
    setItems(result.items);
    setStatus(result.items.length ? `${result.items.length} mục cần duyệt` : "Không còn mục cần duyệt");
  }, [adminToken]);

  async function decide(item: ReviewItem, decision: "approved" | "rejected") {
    const id = `${item.pack_id}:${item.section}`;
    setBusyId(id);
    try {
      await updateReview(item.pack_id, item.section, decision, decision === "approved" ? "Đã duyệt từ giao diện vận hành" : "Đã từ chối từ giao diện vận hành", adminToken);
      await load();
    } finally {
      setBusyId(undefined);
    }
  }

  useEffect(() => {
    const savedToken = window.sessionStorage.getItem("aboard_admin_token") || "";
    setAdminToken(savedToken);
  }, []);

  useEffect(() => {
    if (!adminToken) return;
    window.sessionStorage.setItem("aboard_admin_token", adminToken);
    load().catch((error) => setStatus(error instanceof Error ? error.message : "Không tải được hàng đợi duyệt"));
  }, [adminToken, load]);

  return (
    <main className="min-h-screen bg-paper px-4 py-6">
      <section className="mx-auto grid max-w-5xl gap-4">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold tracking-[0.12em] text-jade">Aboard vận hành</p>
            <h1 className="mt-2 text-3xl font-semibold">Hàng đợi duyệt</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              className="h-10 rounded-md border border-stone-300 bg-white px-3 text-sm"
              type="password"
              placeholder="Token quản trị"
              value={adminToken}
              onChange={(event) => setAdminToken(event.target.value)}
            />
            <button type="button" onClick={load} className="inline-flex items-center gap-2 rounded-md border border-stone-300 bg-white px-3 py-2 text-sm">
              <RefreshCw className="h-4 w-4" />
              Tải lại
            </button>
          </div>
        </header>
        <p className="rounded-md bg-stone-100 px-3 py-2 text-sm text-stone-700">{status}</p>
        <div className="grid gap-3">
          {items.map((item) => {
            const id = `${item.pack_id}:${item.section}`;
            return (
              <article key={id} className="rounded-lg border border-stone-200 bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="text-lg font-semibold">{item.title}</h2>
                    <p className="break-all text-xs text-stone-500">
                      {item.section} / {item.pack_id}
                    </p>
                  </div>
                  <span className="rounded-full bg-orange-50 px-3 py-1 text-xs font-semibold text-coral">{item.confidence}</span>
                </div>
                <p className="mt-3 break-words text-sm leading-6 text-stone-700">{item.reason}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busyId === id}
                    onClick={() => decide(item, "approved")}
                    className="inline-flex items-center gap-2 rounded-md bg-jade px-3 py-2 text-sm font-semibold text-white disabled:bg-stone-300"
                  >
                    <Check className="h-4 w-4" />
                    Duyệt
                  </button>
                  <button
                    type="button"
                    disabled={busyId === id}
                    onClick={() => decide(item, "rejected")}
                    className="inline-flex items-center gap-2 rounded-md bg-orange-50 px-3 py-2 text-sm font-semibold text-coral disabled:bg-stone-100"
                  >
                    <X className="h-4 w-4" />
                    Từ chối
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </section>
    </main>
  );
}
