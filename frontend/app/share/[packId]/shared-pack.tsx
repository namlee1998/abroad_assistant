"use client";

import { Loader2, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { getSharedPack, Pack } from "@/lib/api";

export function SharedPack({ packId, initialToken }: { packId: string; initialToken: string }) {
  const [pack, setPack] = useState<Pack>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    const hashToken = new URLSearchParams(window.location.hash.replace(/^#/, "")).get("token") || "";
    const token = initialToken || hashToken;
    if (!token) {
      setError("Token chia sẻ không hợp lệ hoặc đã hết hạn.");
      return;
    }
    getSharedPack(packId, token).then(setPack).catch((err) => setError(err instanceof Error ? err.message : "Không mở được gói"));
  }, [packId, initialToken]);

  if (error) {
    return (
      <main className="min-h-screen bg-paper px-4 py-8">
        <div className="mx-auto max-w-3xl rounded-lg border border-orange-200 bg-white p-4 text-coral shadow-panel">
          <ShieldAlert className="mb-3 h-6 w-6" />
          {error}
        </div>
      </main>
    );
  }

  if (!pack) {
    return (
      <main className="grid min-h-screen place-items-center bg-paper">
        <Loader2 className="h-8 w-8 animate-spin text-jade" />
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-paper px-4 py-6">
      <section className="mx-auto grid max-w-4xl gap-4">
        <header>
          <p className="text-sm font-semibold tracking-[0.12em] text-jade">Aboard chia sẻ</p>
          <h1 className="mt-2 text-3xl font-semibold">Gói chuẩn bị chuyến đi</h1>
        </header>
        {Object.entries(pack.sections).map(([key, section]) => (
          <article key={key} className="rounded-lg border border-stone-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h2 className="text-xl font-semibold">{section.title || label(key)}</h2>
              {section.needs_human_review ? (
                <span className="rounded-full bg-orange-50 px-3 py-1 text-xs font-semibold text-coral">Cần xác minh</span>
              ) : null}
            </div>
            <div className="mt-3 grid gap-3">
              {Object.entries(section).map(([entryKey, entryValue]) => {
                if (entryKey === "title" || entryKey === "needs_human_review") return null;
                return (
                  <div key={entryKey} className="rounded-md bg-stone-50 p-3 text-sm">
                    <p className="mb-1 text-xs font-semibold text-stone-500">{label(entryKey)}</p>
                    <ValueView value={entryValue} />
                  </div>
                );
              })}
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}

function ValueView({ value }: { value: any }) {
  if (value === null || value === undefined || value === "") return <span className="text-stone-400">Chưa có</span>;
  if (typeof value === "boolean") return <span>{value ? "Có" : "Không"}</span>;
  if (typeof value === "string" && value.startsWith("http")) {
    return (
      <a className="break-all font-medium text-jade underline" href={value} target="_blank" rel="noreferrer">
        {value}
      </a>
    );
  }
  if (Array.isArray(value)) {
    return (
      <ul className="grid gap-2">
        {value.map((item, index) => (
          <li key={index} className="break-words">
            {typeof item === "object" && item !== null ? <ObjectView value={item} /> : String(item)}
          </li>
        ))}
      </ul>
    );
  }
  if (typeof value === "object") return <ObjectView value={value} />;
  return <span className="break-words">{String(value)}</span>;
}

function ObjectView({ value }: { value: any }) {
  return (
    <dl className="grid gap-2">
      {Object.entries(value).map(([key, entryValue]) => (
        <div key={key}>
          <dt className="text-xs font-semibold text-stone-500">{label(key)}</dt>
          <dd className="mt-1 text-stone-700">
            <ValueView value={entryValue} />
          </dd>
        </div>
      ))}
    </dl>
  );
}

function label(value: string) {
  return value
    .replaceAll("_", " ")
    .replace("overview", "Tổng quan")
    .replace("weather", "Thời tiết")
    .replace("payment", "Thanh toán")
    .replace("booking", "Đặt dịch vụ")
    .replace("travel tools", "Công cụ du lịch")
    .replace("flight checklist", "Checklist vé máy bay")
    .replace("hotel checklist", "Checklist khách sạn")
    .replace("tour checklist", "Checklist tour")
    .replace("integration targets", "Điểm tích hợp")
    .replace("search url", "Link tìm kiếm")
    .replace("translation", "Dịch thuật")
    .replace("offline maps", "Bản đồ offline")
    .replace("recommended apps", "App nên cài")
    .replace("sources to verify", "Nguồn cần xác minh")
    .replace("sources", "Nguồn")
    .replace("items", "Danh sách")
    .replace("content", "Nội dung")
    .replace("source", "Nguồn")
    .replace("url", "URL")
    .replace("title", "Tiêu đề")
    .replace("disclaimer", "Lưu ý")
    .replace("verification status", "Trạng thái xác minh")
    .replace("live forecast", "Dự báo API")
    .replace("packing", "Hành lý")
    .replace("destinations", "Điểm đến");
}
