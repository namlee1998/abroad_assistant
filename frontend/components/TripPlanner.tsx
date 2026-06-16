"use client";

import {
  Check,
  Clipboard,
  Download,
  ExternalLink,
  Heart,
  Languages,
  Loader2,
  Map,
  MapPin,
  Plane,
  RotateCcw,
  Search,
  Send,
  Share2,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  createProfile,
  DictionaryEntry,
  exportPack,
  FlightSearchResult,
  generatePack,
  getPack,
  getRecommendations,
  lookupDictionary,
  Pack,
  Recommendation,
  revokeShare,
  searchFlights,
  sendFeedback,
  sharePack,
  streamPack
} from "@/lib/api";
import { travelServiceModules, type TravelServiceModule } from "@/lib/mock-data";

const interests = [
  { id: "nature", label: "Thiên nhiên" },
  { id: "food", label: "Ẩm thực" },
  { id: "city", label: "Đô thị" },
  { id: "culture", label: "Văn hóa" }
];

const destinationImages: Record<string, string> = {
  beijing: "https://images.unsplash.com/photo-1508804185872-d7badad00f7d?auto=format&fit=crop&w=900&q=80",
  shanghai_suzhou: "https://images.unsplash.com/photo-1548919973-5cef591cdbc9?auto=format&fit=crop&w=900&q=80",
  chengdu: "https://images.unsplash.com/photo-1547981609-4b6bfe67ca0b?auto=format&fit=crop&w=900&q=80",
  zhangjiajie: "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=900&q=80",
  xian: "https://images.unsplash.com/photo-1524492412937-b28074a5d7da?auto=format&fit=crop&w=900&q=80",
  hainan: "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=900&q=80"
};

const serviceIcons: Record<TravelServiceModule["id"], LucideIcon> = {
  booking: Plane,
  translation: Languages,
  payment: Clipboard,
  map: Map
};

type DestinationConfig = {
  name: string;
  mapTitle: string;
  center: [number, number];
  airport: { code: string; name: string; chinese: string; duration: string };
  hotelArea: { name: string; chinese: string; detail: string };
  tourName: string;
  tourDetail: string;
  markers: Array<{ id: number; label: string; lng: number; lat: number }>;
};

const DESTINATION_CONFIGS: Record<string, DestinationConfig> = {
  beijing: {
    name: "Bắc Kinh",
    mapTitle: "Beijing day one",
    center: [116.47, 39.96],
    airport: { code: "PEK", name: "Beijing Capital International Airport", chinese: "首都国际机场", duration: "40-60 phút vào trung tâm" },
    hotelArea: { name: "Wangfujing / Qianmen", chinese: "王府井 / 前门", detail: "Gần metro, phố cổ và điểm tham quan chính" },
    tourName: "Vạn Lý Trường Thành + Tử Cấm Thành",
    tourDetail: "Đón tại khách sạn, hướng dẫn tiếng Anh",
    markers: [
      { id: 1, label: "Beijing Capital International Airport", lng: 116.5975, lat: 40.0799 },
      { id: 2, label: "Tiananmen Square", lng: 116.3975, lat: 39.9087 },
      { id: 3, label: "Wangfujing Street", lng: 116.4123, lat: 39.9145 }
    ]
  },
  shanghai_suzhou: {
    name: "Thượng Hải",
    mapTitle: "Shanghai day one",
    center: [121.61, 31.2],
    airport: { code: "PVG", name: "Shanghai Pudong International Airport", chinese: "上海浦东国际机场", duration: "45-60 phút vào trung tâm" },
    hotelArea: { name: "People's Square / Nanjing Road", chinese: "人民广场 / 南京路", detail: "Gần metro, dễ đi bộ ăn uống, phù hợp nhóm lần đầu" },
    tourName: "Tô Châu cổ trấn + vườn cổ",
    tourDetail: "Đón tại trung tâm, có hotline tiếng Anh",
    markers: [
      { id: 1, label: "Shanghai Pudong International Airport", lng: 121.8052, lat: 31.1443 },
      { id: 2, label: "People's Square", lng: 121.475, lat: 31.232 },
      { id: 3, label: "Nanjing Road Pedestrian Street", lng: 121.484, lat: 31.235 }
    ]
  },
  chengdu: {
    name: "Thành Đô",
    mapTitle: "Chengdu day one",
    center: [104.22, 30.5],
    airport: { code: "TFU", name: "Chengdu Tianfu International Airport", chinese: "成都天府国际机场", duration: "50-70 phút vào trung tâm" },
    hotelArea: { name: "Kuanzhai Alley / Tianfu Square", chinese: "宽窄巷子 / 天府广场", detail: "Trung tâm văn hóa, đi bộ đến phố cổ và ẩm thực" },
    tourName: "Gấu trúc Bifengxia + Kuanzhai Alley",
    tourDetail: "Tour trong ngày, có hướng dẫn tiếng Anh",
    markers: [
      { id: 1, label: "Chengdu Tianfu International Airport", lng: 104.441, lat: 30.312 },
      { id: 2, label: "Kuanzhai Alley (Wide & Narrow Alley)", lng: 104.055, lat: 30.67 },
      { id: 3, label: "Tianfu Square", lng: 104.066, lat: 30.657 }
    ]
  },
  zhangjiajie: {
    name: "Trương Gia Giới",
    mapTitle: "Zhangjiajie day one",
    center: [110.5, 29.2],
    airport: { code: "DYG", name: "Zhangjiajie Hehua International Airport", chinese: "张家界荷花国际机场", duration: "30-40 phút vào trung tâm" },
    hotelArea: { name: "Wulingyuan Scenic Area", chinese: "武陵源景区", detail: "Gần cổng vào khu danh lam, dễ di chuyển" },
    tourName: "Thiên Môn Sơn + Rừng đá Avatar",
    tourDetail: "Tour đầy đủ trong ngày, khởi hành sớm",
    markers: [
      { id: 1, label: "Zhangjiajie Hehua Airport", lng: 110.443, lat: 29.103 },
      { id: 2, label: "Tianmen Mountain (Tianmenshan)", lng: 110.478, lat: 29.052 },
      { id: 3, label: "Wulingyuan Scenic Area Entrance", lng: 110.55, lat: 29.346 }
    ]
  },
  xian: {
    name: "Tây An",
    mapTitle: "Xi'an day one",
    center: [108.84, 34.34],
    airport: { code: "XIY", name: "Xi'an Xianyang International Airport", chinese: "西安咸阳国际机场", duration: "40-60 phút vào trung tâm" },
    hotelArea: { name: "Bell Tower / Muslim Quarter", chinese: "钟楼 / 回民街", detail: "Trung tâm lịch sử, gần phố Hồi giáo và ẩm thực" },
    tourName: "Đội quân đất nung Tần Thủy Hoàng",
    tourDetail: "Đón tại trung tâm, có thuyết minh tiếng Anh",
    markers: [
      { id: 1, label: "Xi'an Xianyang International Airport", lng: 108.752, lat: 34.447 },
      { id: 2, label: "Bell Tower (Zhonglou)", lng: 108.94, lat: 34.261 },
      { id: 3, label: "Muslim Quarter (Huimin Street)", lng: 108.936, lat: 34.266 }
    ]
  },
  hainan: {
    name: "Hải Nam",
    mapTitle: "Hainan day one",
    center: [109.53, 18.27],
    airport: { code: "SYX", name: "Sanya Phoenix International Airport", chinese: "三亚凤凰国际机场", duration: "20-30 phút vào trung tâm" },
    hotelArea: { name: "Yalong Bay / Sanya Bay", chinese: "亚龙湾 / 三亚湾", detail: "Khu resort ven biển, nhiều khách sạn 4-5 sao" },
    tourName: "Yalong Bay + Đảo Lộc Hồi",
    tourDetail: "Tour nửa ngày, có hoạt động biển",
    markers: [
      { id: 1, label: "Sanya Phoenix International Airport", lng: 109.412, lat: 18.303 },
      { id: 2, label: "Yalong Bay (Yalong Wan)", lng: 109.639, lat: 18.229 },
      { id: 3, label: "Sanya Bay (Sanya Wan)", lng: 109.45, lat: 18.27 }
    ]
  }
};

const pageOneTabs = ["overview", "weather", "visa", "payment", "internet", "sources_to_verify"];
const pageTwoModules = travelServiceModules.filter((item) => item.id !== "payment");

export function TripPlanner() {
  const [month, setMonth] = useState(10);
  const [duration, setDuration] = useState(5);
  const [partySize, setPartySize] = useState(2);
  const [selectedInterests, setSelectedInterests] = useState<string[]>(["culture", "food"]);
  const [experience, setExperience] = useState<"first_time" | "returning">("first_time");
  const [travelPurpose, setTravelPurpose] = useState<"tourism" | "family_visit" | "business">("tourism");
  const [originCity, setOriginCity] = useState<"hanoi" | "hcm" | "danang">("hanoi");
  const [marriageCertHistory, setMarriageCertHistory] = useState(false);
  const [profileId, setProfileId] = useState<string>();
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [selectedDestinations, setSelectedDestinations] = useState<string[]>([]);
  const [pack, setPack] = useState<Pack>();
  const [activeTab, setActiveTab] = useState("overview");
  const [status, setStatus] = useState<string>();
  const [exportText, setExportText] = useState<string>();
  const [shareUrl, setShareUrl] = useState<string>();
  const [pdfUrl, setPdfUrl] = useState<string>();
  const [feedbackStatus, setFeedbackStatus] = useState<string>();
  const [streamedSections, setStreamedSections] = useState<string[]>([]);
  const [activeModule, setActiveModule] = useState<TravelServiceModule["id"]>("booking");
  const [busy, setBusy] = useState(false);

  const canCreate = selectedInterests.length > 0 && !busy;
  const tabs = useMemo(() => (pack ? pageOneTabs.filter((tab) => pack.sections[tab]) : []), [pack]);
  const currentDestId = selectedDestinations[0] ?? "shanghai_suzhou";
  const destConfig = useMemo(
    () => DESTINATION_CONFIGS[currentDestId] ?? DESTINATION_CONFIGS.shanghai_suzhou,
    [currentDestId]
  );
  const originAirport = ({ hanoi: "HAN", hcm: "SGN", danang: "DAD" } as const)[originCity];
  const activeServiceDynamic = useMemo(() => {
    const base = travelServiceModules.find((item) => item.id === activeModule) ?? travelServiceModules[0];
    if (activeModule === "booking") {
      return {
        ...base,
        items: [
          { type: "Khu lưu trú gợi ý", title: destConfig.hotelArea.name, detail: destConfig.hotelArea.detail, status: "Ưu tiên hoàn hủy miễn phí" },
          { type: "Lịch trình tham khảo", title: destConfig.tourName, detail: destConfig.tourDetail, status: "Xác nhận điểm đón trước khi đặt" }
        ]
      };
    }
    if (activeModule === "map") {
      return {
        ...base,
        items: [
          { type: "Sân bay", title: destConfig.airport.name, detail: `${destConfig.airport.chinese} - lưu terminal và quầy đổi SIM/eSIM`, price: destConfig.airport.duration, status: "Đi metro hoặc taxi chính thức" },
          { type: "Khách sạn", title: destConfig.hotelArea.name, detail: `${destConfig.hotelArea.chinese} - khu dễ nối metro`, price: `Trung tâm ${destConfig.name}`, status: "Lưu địa chỉ tiếng Trung" },
          { type: "Điểm hẹn tour", title: destConfig.markers[2]?.label ?? destConfig.tourName, detail: "Điểm hẹn dễ nhận diện", price: "10 phút đi bộ từ metro", status: "Có mặt sớm 15 phút" }
        ]
      };
    }
    return base;
  }, [activeModule, destConfig]);

  async function start() {
    if (!canCreate) return;
    setBusy(true);
    setStatus("Đang tạo hồ sơ chuyến đi...");
    try {
      const profile = await createProfile({
        month,
        duration_days: duration,
        party_size: partySize,
        interests: selectedInterests,
        experience_level: experience,
        travel_purpose: travelPurpose,
        marriage_cert_history: marriageCertHistory,
        origin_city: originCity
      });
      setProfileId(profile.profile_id);
      setStatus("Đang tạo gợi ý điểm đến...");
      const recs = await getRecommendations(profile.profile_id);
      setRecommendations(recs.recommendations);
      setSelectedDestinations([recs.recommendations[0]?.destination_id].filter(Boolean));
      setPack(undefined);
      setExportText(undefined);
      setShareUrl(undefined);
      setPdfUrl(undefined);
      setStreamedSections([]);
      setStatus("Đã có gợi ý. Chọn điểm đến để tạo gói.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Có lỗi xảy ra");
    } finally {
      setBusy(false);
    }
  }

  async function makePack() {
    if (!profileId || selectedDestinations.length === 0) return;
    setBusy(true);
    setStatus("Đang tạo gói chuẩn bị chuyến đi...");
    try {
      const generated = await generatePack(profileId, selectedDestinations);
      setPack({ pack_id: generated.pack_id, profile_id: profileId, sections: {}, sources: [], export_status: "ready", generated_at: new Date().toISOString() });
      setActiveTab("overview");
      setStatus("Đang nhận từng phần của gói...");
      await new Promise<void>((resolve) => {
        streamPack(
          generated.pack_id,
          (section, content) => {
            setStreamedSections((current) => (current.includes(section) ? current : [...current, section]));
            setPack((current) => {
              if (!current) return current;
              return { ...current, sections: { ...current.sections, [section]: content } };
            });
          },
          () => resolve(),
          () => resolve()
        );
      });
      const nextPack = await getPack(generated.pack_id);
      setPack(nextPack);
      setStatus("Gói đã sẵn sàng.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Có lỗi xảy ra");
    } finally {
      setBusy(false);
    }
  }

  async function copyExport() {
    if (!pack) return;
    const result = await exportPack(pack.pack_id, "text");
    setExportText(result.text);
    if (result.text) await navigator.clipboard?.writeText(result.text);
  }

  async function createPdf() {
    if (!pack) return;
    const result = await exportPack(pack.pack_id, "pdf");
    if (result.download_url) {
      setPdfUrl(result.download_url);
      window.open(result.download_url, "_blank", "noopener,noreferrer");
    } else {
      setStatus("Chưa tạo được PDF. Bạn vẫn có thể sao chép nội dung dạng text.");
    }
  }

  async function createShare() {
    if (!pack) return;
    const result = await sharePack(pack.pack_id);
    setShareUrl(`${window.location.origin}${result.share_url}`);
  }

  async function removeShare() {
    if (!pack) return;
    await revokeShare(pack.pack_id);
    setShareUrl(undefined);
  }

  async function rate(rating: "helpful" | "unhelpful" | "wrong_source") {
    await sendFeedback(activeTab, rating);
    setFeedbackStatus(rating === "helpful" ? "Đã ghi nhận đánh giá hữu ích." : "Đã ghi nhận để kiểm tra lại nội dung.");
  }

  function toggleInterest(id: string) {
    setSelectedInterests((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  function toggleDestination(id: string) {
    setSelectedDestinations([id]);
  }

  return (
    <main className="min-h-screen bg-[#f4eee6] text-ink">
      <section className="border-b border-red-900/20 bg-[#b83224] text-white">
        <div className="mx-auto grid min-h-[150px] max-w-7xl place-items-center px-4 py-8 text-center sm:px-6 lg:px-8">
          <div>
            <p className="text-sm font-semibold text-red-100">中文旅游 · Zhong Wen Lu You</p>
            <h1 className="mt-2 text-4xl font-bold leading-tight">Khám phá Trung Quốc</h1>
            <p className="mt-3 text-sm font-medium text-red-100">Lập hồ sơ chuyến đi, chọn điểm đến và tạo bảng chuẩn bị trước khi khởi hành</p>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-5 px-4 py-5 sm:px-6 lg:grid-cols-[360px_1fr] lg:px-8">
        <aside className="self-start rounded-xl border border-stone-200 bg-white p-4 shadow-panel">
          <div className="mb-4">
            <p className="text-sm font-semibold text-[#b83224]">Hồ sơ chuyến đi</p>
            <h2 className="mt-1 text-xl font-bold">Thông tin đầu vào</h2>
          </div>

          <div className="grid gap-4">
            <SelectField label="Nơi khởi hành" value={originCity} onChange={(value) => setOriginCity(value as "hanoi" | "hcm" | "danang")} options={[
              ["hanoi", "Hà Nội"],
              ["hcm", "TP. Hồ Chí Minh"],
              ["danang", "Đà Nẵng"]
            ]} />

            <div className="grid grid-cols-3 gap-3">
              <NumberField label="Tháng" min={1} max={12} value={month} onChange={setMonth} />
              <NumberField label="Số ngày" min={1} max={30} value={duration} onChange={setDuration} />
              <NumberField label="Số người" min={1} max={20} value={partySize} onChange={setPartySize} />
            </div>

            <fieldset className="grid gap-2">
              <legend className="text-sm font-medium">Sở thích</legend>
              <div className="grid grid-cols-2 gap-2">
                {interests.map((item) => (
                  <button key={item.id} type="button" onClick={() => toggleInterest(item.id)} className={`rounded-xl border px-3 py-2 text-left text-sm transition ${selectedInterests.includes(item.id) ? "border-[#b83224] bg-red-50 text-[#9f261a]" : "border-stone-300 bg-white hover:border-stone-500"}`}>
                    {item.label}
                  </button>
                ))}
              </div>
            </fieldset>

            <SelectField label="Kinh nghiệm" value={experience} onChange={(value) => setExperience(value as "first_time" | "returning")} options={[
              ["first_time", "Lần đầu đi Trung Quốc"],
              ["returning", "Đã từng đi"]
            ]} />

            <SelectField label="Mục đích chuyến đi" value={travelPurpose} onChange={(value) => setTravelPurpose(value as "tourism" | "family_visit" | "business")} options={[
              ["tourism", "Du lịch"],
              ["family_visit", "Thăm thân"],
              ["business", "Công việc / hội nghị"]
            ]} />

            <label className="flex items-start gap-3 rounded-xl border border-stone-200 bg-stone-50 p-3 text-sm">
              <input className="mt-1 h-4 w-4 accent-[#b83224]" type="checkbox" checked={marriageCertHistory} onChange={(event) => setMarriageCertHistory(event.target.checked)} />
              <span>Từng xin chứng nhận lãnh sự cho giấy xác nhận hôn nhân với công dân Trung Quốc</span>
            </label>

            <button type="button" onClick={start} disabled={!canCreate} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#c73524] px-4 py-2 font-semibold text-white shadow-md transition hover:bg-[#a92a1d] disabled:cursor-not-allowed disabled:bg-stone-300">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Tạo gợi ý
            </button>

            {status ? <StatusBox status={status} /> : null}
            {streamedSections.length > 0 ? <div className="rounded-xl border border-teal-100 bg-teal-50 px-3 py-2 text-sm text-jade">Đã nhận: {streamedSections.map(label).join(", ")}</div> : null}
          </div>
        </aside>

        <div className="grid min-w-0 gap-5">
          <section className="overflow-hidden rounded-xl bg-white shadow-panel">
            <div className="relative min-h-[220px] bg-[url('https://images.unsplash.com/photo-1508804185872-d7badad00f7d?auto=format&fit=crop&w=1400&q=82')] bg-cover bg-center">
              <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(75,29,18,0.62),rgba(75,29,18,0.22))]" />
              <div className="absolute bottom-5 left-5 right-5 text-white">
                <p className="text-sm font-semibold text-amber-100">Chào mừng bạn đến</p>
                <h2 className="text-4xl font-bold">Trung Quốc</h2>
              </div>
            </div>
            <div className="grid gap-3 p-3 md:grid-cols-3">
              <WorkflowStep number="1" title="Điền thông tin" description="Tháng, số ngày, sở thích và mục đích chuyến đi" />
              <WorkflowStep number="2" title="Chọn điểm đến" description="Hệ thống đề xuất top 3 để bạn chọn một lịch trình" />
              <WorkflowStep number="3" title="Tạo bảng chuẩn bị" description="Tổng quan, thời tiết, visa, payment, internet và nguồn" />
            </div>
          </section>

          <SummaryStrip recommendations={recommendations} selectedCount={selectedDestinations.length} pack={pack} />

          {recommendations.length > 0 ? (
            <section className="grid gap-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-[#b83224]">Gợi ý hàng đầu</p>
                  <h2 className="text-2xl font-bold">Chọn lịch trình phù hợp</h2>
                </div>
                <button type="button" onClick={makePack} disabled={busy || selectedDestinations.length === 0} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#c73524] px-4 py-2 text-sm font-semibold text-white shadow-md transition hover:bg-[#a92a1d] disabled:bg-stone-300">
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                  Tạo bảng chuẩn bị
                </button>
              </div>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {recommendations.map((item) => (
                  <DestinationCard key={item.destination_id} item={item} selected={selectedDestinations.includes(item.destination_id)} onToggle={() => toggleDestination(item.destination_id)} />
                ))}
              </div>
            </section>
          ) : (
            <EmptyState />
          )}

          {pack ? (
            <section className="overflow-hidden rounded-xl border border-stone-200 bg-white shadow-panel">
              <div className="border-b border-stone-200 bg-white p-4">
                <p className="text-sm font-semibold text-[#b83224]">Bảng chuẩn bị chuyến đi</p>
                <h2 className="text-2xl font-bold">Thông tin cần xử lý trước khi đi</h2>
                <p className="mt-1 text-sm text-stone-600">Tập trung vào các mục quyết định chất lượng chuyến đi: tổng quan, thời tiết, visa, payment, internet và nguồn kiểm chứng.</p>
              </div>
              <AgentWorkflow trace={pack.sections.agent_trace} />
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 bg-[#fff8ef] p-3">
                <div className="flex max-w-full gap-1 overflow-x-auto pb-1">
                  {tabs.map((tab) => (
                    <button key={tab} type="button" onClick={() => setActiveTab(tab)} className={`shrink-0 rounded-full px-3 py-2 text-sm transition ${activeTab === tab ? "bg-[#c73524] text-white" : "bg-white text-stone-700 hover:bg-stone-100"}`}>
                      {label(tab)}
                    </button>
                  ))}
                </div>
                <div className="flex flex-wrap gap-2">
                  <ActionButton onClick={copyExport} icon={Clipboard} label="Sao chép" />
                  <ActionButton onClick={createPdf} icon={Download} label="PDF" />
                  <ActionButton onClick={createShare} icon={Share2} label="Chia sẻ" />
                </div>
              </div>
              <PackSection sectionName={activeTab} section={pack.sections[activeTab]} />
              <div className="flex flex-wrap items-center gap-2 border-t border-stone-200 bg-stone-50 p-3">
                <button type="button" onClick={() => rate("helpful")} className="inline-flex items-center gap-2 rounded-full bg-teal-50 px-3 py-2 text-sm font-medium text-jade">
                  <ThumbsUp className="h-4 w-4" />
                  Hữu ích
                </button>
                <button type="button" onClick={() => rate("wrong_source")} className="inline-flex items-center gap-2 rounded-full bg-orange-50 px-3 py-2 text-sm font-medium text-coral">
                  <ThumbsDown className="h-4 w-4" />
                  Sai nguồn
                </button>
                {feedbackStatus ? <span className="text-sm text-stone-600">{feedbackStatus}</span> : null}
              </div>
              {shareUrl ? (
                <div className="flex flex-wrap items-center gap-2 border-t border-stone-200 p-3 text-sm text-stone-700">
                  <a className="break-all font-medium text-jade underline" href={shareUrl} target="_blank" rel="noreferrer">{shareUrl}</a>
                  <button type="button" onClick={removeShare} className="inline-flex items-center gap-2 rounded-md border border-stone-300 px-3 py-2 text-sm">
                    <RotateCcw className="h-4 w-4" />
                    Thu hồi
                  </button>
                </div>
              ) : null}
              {pdfUrl ? (
                <p className="border-t border-stone-200 p-3 text-sm">
                  <a className="inline-flex items-center gap-2 text-jade underline" href={pdfUrl} target="_blank" rel="noreferrer">
                    <ExternalLink className="h-4 w-4" />
                    Mở bản PDF
                  </a>
                </p>
              ) : null}
              {exportText ? <textarea className="m-3 h-44 w-[calc(100%-1.5rem)] rounded-md border border-stone-300 p-3 text-sm" value={exportText} readOnly /> : null}
            </section>
          ) : null}

          {selectedDestinations.length > 0 ? (
            <section className="grid gap-4 pt-2">
              <div>
                <h2 className="text-2xl font-bold">Công cụ hỗ trợ cho điểm đến đã chọn</h2>
                <p className="mt-1 text-sm text-stone-600">Đặt dịch vụ, chuẩn bị câu dịch và lưu bản đồ offline theo điểm đến đã chọn.</p>
              </div>
              <div className="grid gap-3 md:grid-cols-3">
                {pageTwoModules.map((item) => {
                  const Icon = serviceIcons[item.id];
                  const isActive = activeModule === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setActiveModule(item.id)}
                      className={`rounded-xl border p-3 text-left transition ${isActive ? "border-[#c73524] bg-[#fff6ee] shadow-md" : "border-stone-200 bg-white hover:border-[#d45646]"}`}
                    >
                      <div className="flex min-h-[62px] items-center gap-3">
                        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full ${isActive ? "bg-red-100 text-[#b83224]" : "bg-red-50 text-[#b83224]"}`}>
                          <Icon className="h-5 w-5" />
                        </span>
                        <div className="min-w-0">
                          <p className="font-semibold">{item.title}</p>
                          <p className="text-sm leading-5 text-stone-500">{item.subtitle}</p>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
              <ServiceModulePanel
                module={activeServiceDynamic}
                icon={serviceIcons[activeServiceDynamic.id]}
                mapMarkers={destConfig.markers}
                mapTitle={destConfig.mapTitle}
                mapCenter={destConfig.center}
                originAirport={originAirport}
                destinationAirport={destConfig.airport.code}
                adults={partySize}
              />
            </section>
          ) : null}
        </div>
      </section>
    </main>
  );
}

function ServiceModulePanel({ module, icon: Icon, mapMarkers, mapTitle, mapCenter, originAirport, destinationAirport, adults }: {
  module: TravelServiceModule;
  icon: LucideIcon;
  mapMarkers: MapMarker[];
  mapTitle: string;
  mapCenter: [number, number];
  originAirport: string;
  destinationAirport: string;
  adults: number;
}) {
  if (module.id === "map") {
    return <OfflineMapPanel module={module} icon={Icon} mapMarkers={mapMarkers} mapTitle={mapTitle} mapCenter={mapCenter} />;
  }
  if (module.id === "booking") {
    return <BookingPanel module={module} icon={Icon} originAirport={originAirport} destinationAirport={destinationAirport} adults={adults} />;
  }
  if (module.id === "translation") {
    return <TranslationPanel module={module} icon={Icon} />;
  }

  return (
    <section className="overflow-hidden rounded-xl border border-stone-200 bg-white shadow-panel">
      <div className="border-b border-stone-200 bg-[#fff8ef] p-4">
        <div className="flex gap-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-red-50 text-[#b83224]">
            <Icon className="h-6 w-6" />
          </span>
          <div>
            <p className="text-sm font-semibold text-[#b83224]">{module.subtitle}</p>
            <h2 className="text-2xl font-bold">{module.title}</h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-stone-600">{module.summary}</p>
          </div>
        </div>
      </div>

      <div className="grid gap-4 p-4 xl:grid-cols-[1fr_320px]">
        <div className="grid gap-4">
          <div className="grid gap-3 md:grid-cols-3">
          {module.items.map((item) => (
            <div key={`${module.id}-${item.title}`} className="grid gap-3 rounded-xl border border-stone-200 bg-white p-4">
              <div>
                <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-600">{item.type}</span>
                <h3 className="mt-3 text-lg font-bold leading-snug">{item.title}</h3>
              </div>
              <p className="text-sm leading-6 text-stone-600">{item.detail}</p>
              <div className="mt-auto grid gap-1">
                {item.price ? <p className="text-sm font-semibold text-[#b83224]">{item.price}</p> : null}
                <p className="text-xs font-medium text-jade">{item.status}</p>
              </div>
            </div>
          ))}
          </div>
        </div>

        <div className="rounded-xl border border-teal-100 bg-teal-50 p-4">
          <div className="flex items-center gap-2 text-jade">
            <Check className="h-5 w-5" />
            <h3 className="font-bold">Việc cần làm</h3>
          </div>
          <ul className="mt-3 grid gap-3 text-sm leading-6 text-stone-700">
            {module.checklist.map((item) => (
              <li key={item} className="flex gap-2">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-jade" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

type MapMarker = { id: number; label: string; lng: number; lat: number };

function BookingPanel({ module, icon: Icon, originAirport, destinationAirport, adults }: {
  module: TravelServiceModule;
  icon: LucideIcon;
  originAirport: string;
  destinationAirport: string;
  adults: number;
}) {
  return (
    <section className="overflow-hidden rounded-xl border border-stone-200 bg-white shadow-panel">
      <ModuleHeader module={module} icon={Icon} />
      <div className="grid gap-4 p-4 xl:grid-cols-[1fr_320px]">
        <div className="grid gap-4">
          <LiveFlightSearch fromAirport={originAirport} toAirport={destinationAirport} adults={adults} />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Chuẩn bị tại điểm đến</p>
            <div className="mt-2 grid gap-3 md:grid-cols-2">
              {module.items.map((item) => (
                <div key={`${module.id}-${item.title}`} className="rounded-xl border border-stone-200 bg-white p-4">
                  <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-600">{item.type}</span>
                  <h3 className="mt-3 text-lg font-bold leading-snug">{item.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-stone-600">{item.detail}</p>
                  <p className="mt-3 text-xs font-medium text-jade">{item.status}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
        <ModuleChecklist items={module.checklist} />
      </div>
    </section>
  );
}

function TranslationPanel({ module, icon: Icon }: { module: TravelServiceModule; icon: LucideIcon }) {
  return (
    <section className="overflow-hidden rounded-xl border border-stone-200 bg-white shadow-panel">
      <ModuleHeader module={module} icon={Icon} />
      <div className="grid gap-4 p-4 xl:grid-cols-[1fr_320px]">
        <DictionaryLookup />
        <ModuleChecklist items={module.checklist} />
      </div>
    </section>
  );
}

function ModuleHeader({ module, icon: Icon }: { module: TravelServiceModule; icon: LucideIcon }) {
  return (
    <div className="border-b border-stone-200 bg-[#fff8ef] p-4">
      <div className="flex gap-3">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-red-50 text-[#b83224]">
          <Icon className="h-6 w-6" />
        </span>
        <div>
          <p className="text-sm font-semibold text-[#b83224]">{module.subtitle}</p>
          <h2 className="text-2xl font-bold">{module.title}</h2>
          <p className="mt-1 max-w-3xl text-sm leading-6 text-stone-600">{module.summary}</p>
        </div>
      </div>
    </div>
  );
}

function ModuleChecklist({ items }: { items: string[] }) {
  return (
    <div className="rounded-xl border border-teal-100 bg-teal-50 p-4">
      <div className="flex items-center gap-2 text-jade">
        <Check className="h-5 w-5" />
        <h3 className="font-bold">Việc cần làm</h3>
      </div>
      <ul className="mt-3 grid gap-3 text-sm leading-6 text-stone-700">
        {items.map((item) => (
          <li key={item} className="flex gap-2">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-jade" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function OfflineMapPanel({ module, icon: Icon, mapMarkers, mapTitle, mapCenter }: { module: TravelServiceModule; icon: LucideIcon; mapMarkers: MapMarker[]; mapTitle: string; mapCenter: [number, number] }) {
  return (
    <section className="overflow-hidden rounded-xl border border-stone-200 bg-white shadow-panel">
      <div className="border-b border-stone-200 bg-[#fff8ef] p-4">
        <div className="flex gap-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-red-50 text-[#b83224]">
            <Icon className="h-6 w-6" />
          </span>
          <div>
            <p className="text-sm font-semibold text-[#b83224]">{module.subtitle}</p>
            <h2 className="text-2xl font-bold">{module.title}</h2>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-stone-600">{module.summary}</p>
          </div>
        </div>
      </div>

      <div className="grid gap-4 p-4 xl:grid-cols-[1fr_320px]">
        <InteractiveMap markers={mapMarkers} mapTitle={mapTitle} center={mapCenter} />
        <div className="grid gap-3">
          {module.items.map((item, index) => (
            <div key={item.title} className="rounded-xl border border-stone-200 bg-white p-4">
              <div className="flex items-start gap-3">
                <span className="mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-[#c73524] text-xs font-bold text-white">{index + 1}</span>
                <div>
                  <p className="text-xs font-semibold uppercase text-stone-500">{item.type}</p>
                  <h3 className="mt-1 font-bold leading-snug">{item.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-stone-600">{item.detail}</p>
                  <p className="mt-2 text-sm font-semibold text-[#b83224]">{item.price}</p>
                  <p className="mt-1 text-xs font-medium text-jade">{item.status}</p>
                </div>
              </div>
            </div>
          ))}
          <div className="rounded-xl border border-teal-100 bg-teal-50 p-4">
            <div className="flex items-center gap-2 text-jade">
              <Check className="h-5 w-5" />
              <h3 className="font-bold">Việc cần làm</h3>
            </div>
            <ul className="mt-3 grid gap-3 text-sm leading-6 text-stone-700">
              {module.checklist.map((item) => (
                <li key={item} className="flex gap-2">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-jade" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

function InteractiveMap({ markers, mapTitle, center }: { markers: MapMarker[]; mapTitle: string; center: [number, number] }) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let removed = false;
    let map: import("maplibre-gl").Map | undefined;
    void import("maplibre-gl").then(({ default: maplibregl }) => {
      if (!container.current || removed) return;
      map = new maplibregl.Map({
        container: container.current,
        center,
        zoom: 9,
        style: {
          version: 8,
          sources: {
            osm: {
              type: "raster",
              tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
              attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            }
          },
          layers: [{ id: "osm", type: "raster", source: "osm" }]
        }
      });
      map.addControl(new maplibregl.NavigationControl(), "top-right");
      markers.forEach((marker) => {
        const element = document.createElement("div");
        element.className = "grid h-8 w-8 place-items-center rounded-full border-2 border-white bg-[#d22d20] text-xs font-bold text-white shadow-lg";
        element.textContent = String(marker.id);
        new maplibregl.Marker({ element })
          .setLngLat([marker.lng, marker.lat])
          .setPopup(new maplibregl.Popup({ offset: 18 }).setText(marker.label))
          .addTo(map!);
      });
    });
    return () => {
      removed = true;
      map?.remove();
    };
  }, [center, markers]);

  return (
    <div className="relative min-h-[420px] overflow-hidden rounded-xl border border-stone-300 bg-stone-100 shadow-inner">
      <div ref={container} className="absolute inset-0" />
      <div className="pointer-events-none absolute left-4 top-4 rounded-xl bg-white/90 px-4 py-3 shadow-md backdrop-blur">
        <p className="text-xs font-semibold uppercase text-stone-500">MapLibre + OpenStreetMap</p>
        <p className="text-lg font-bold">{mapTitle}</p>
      </div>
    </div>
  );
}

function DictionaryLookup() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<DictionaryEntry[]>([]);
  const [message, setMessage] = useState("Nhập chữ Hán, pinyin hoặc nghĩa tiếng Anh để tra cứu.");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    try {
      const response = await lookupDictionary(query);
      setResults(response.results);
      setMessage(response.count ? `${response.count} kết quả từ CC-CEDICT local.` : "Không tìm thấy mục từ phù hợp.");
    } catch {
      setResults([]);
      setMessage("Không tra cứu được CC-CEDICT. Kiểm tra backend và file app/data/cedict.txt.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="grid min-h-[390px] gap-4 rounded-xl border border-stone-200 bg-[#fffdf9] p-4 lg:grid-cols-[minmax(220px,0.8fr)_minmax(0,1.2fr)]">
      <div className="flex flex-col">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-[#b83224]">CC-CEDICT local</p>
          <h3 className="mt-1 text-xl font-bold">Tra từ Trung - Anh</h3>
          <p className="mt-2 text-sm leading-6 text-stone-600">Dữ liệu đọc từ file từ điển offline trên backend, không dùng câu mẫu dựng sẵn.</p>
        </div>
        <textarea
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          className="mt-4 min-h-32 resize-none rounded-xl border border-stone-300 bg-white p-3 text-lg outline-none transition focus:border-[#b83224] focus:ring-2 focus:ring-red-100"
          placeholder="Nhập 你好, ni hao hoặc hello..."
        />
        <button type="submit" disabled={busy || !query.trim()} className="mt-3 inline-flex items-center justify-center gap-2 rounded-xl bg-[#b83224] px-4 py-3 font-semibold text-white transition hover:bg-[#9f261a] disabled:cursor-not-allowed disabled:opacity-50">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          {busy ? "Đang tra cứu..." : "Tra cứu"}
        </button>
        <p className="mt-3 text-xs leading-5 text-stone-500">{message}</p>
      </div>

      <div className="min-h-64 rounded-xl border border-stone-200 bg-white p-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Kết quả tra cứu</p>
        {results.length ? (
          <div className="mt-3 grid max-h-[330px] gap-2 overflow-auto">
          {results.map((entry, index) => (
            <div key={`${entry.simplified}-${entry.pinyin}-${index}`} className="rounded-lg border border-stone-100 bg-stone-50 p-3 text-sm">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <p className="text-xl font-bold">{entry.simplified}</p>
                {entry.traditional !== entry.simplified ? <p className="text-stone-500">{entry.traditional}</p> : null}
                <p className="font-medium text-[#b83224]">{entry.pinyin_marks}</p>
              </div>
              <p className="mt-2 leading-6 text-stone-600">{entry.definitions.slice(0, 4).join("; ")}</p>
            </div>
          ))}
          </div>
        ) : (
          <div className="grid min-h-56 place-items-center text-center text-sm leading-6 text-stone-400">
            <p>Kết quả sẽ xuất hiện tại đây.</p>
          </div>
        )}
      </div>
    </form>
  );
}

function LiveFlightSearch({ fromAirport, toAirport, adults }: { fromAirport: string; toAirport: string; adults: number }) {
  const [departureDate, setDepartureDate] = useState(() => {
    const value = new Date();
    value.setDate(value.getDate() + 30);
    return value.toISOString().slice(0, 10);
  });
  const [result, setResult] = useState<FlightSearchResult>();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const googleFlightsUrl = `https://www.google.com/travel/flights?q=${encodeURIComponent(`Flights from ${fromAirport} to ${toAirport} on ${departureDate}`)}`;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      setResult(await searchFlights(fromAirport, toAirport, departureDate, adults));
    } catch (caught) {
      setResult(undefined);
      setError(caught instanceof Error ? caught.message : "Không gọi được API tìm vé.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="rounded-xl border border-stone-200 bg-[#fffdf9] p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-[#b83224]">Dữ liệu live</p>
          <h3 className="mt-1 text-xl font-bold">Tìm chuyến bay</h3>
          <p className="mt-1 text-sm text-stone-600">Kiểm tra giá theo ngày trực tiếp. Không hiển thị giá ước tính hardcode.</p>
        </div>
        <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-jade">{adults} hành khách</span>
      </div>
      <div className="mt-4 grid gap-2 sm:grid-cols-[auto_minmax(170px,1fr)_auto]">
        <span className="rounded-xl border border-stone-200 bg-white px-4 py-3 text-sm font-bold">{fromAirport} → {toAirport}</span>
        <input type="date" value={departureDate} onChange={(event) => setDepartureDate(event.target.value)} className="rounded-xl border border-stone-300 bg-white px-3 py-2 outline-none transition focus:border-[#b83224] focus:ring-2 focus:ring-red-100" />
        <button type="submit" disabled={busy} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#b83224] px-4 py-3 font-semibold text-white transition hover:bg-[#9f261a] disabled:opacity-60">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          {busy ? "Đang kiểm tra..." : "Kiểm tra giá live"}
        </button>
      </div>

      {error ? <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-[#b83224]">Không kết nối được API tìm vé. Bạn vẫn có thể mở Google Flights để kiểm tra trực tiếp.</p> : null}
      {result ? <p className={`mt-3 rounded-lg px-3 py-2 text-sm ${result.status === "ok" ? "bg-teal-50 text-jade" : "bg-amber-50 text-saffron"}`}>{flightStatusMessage(result)}</p> : null}

      {result?.flights.length ? (
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {result.flights.map((flight, index) => (
            <div key={`${flightValue(flight, "name")}-${index}`} className="rounded-lg border border-stone-200 bg-white p-3 text-sm">
              <div className="flex items-start justify-between gap-3">
                <p className="font-bold">{flightValue(flight, "name", "airline") || "Chuyến bay"}</p>
                <p className="font-bold text-[#b83224]">{flightValue(flight, "price") || "Xem giá"}</p>
              </div>
              <p className="mt-2 text-stone-600">{flightValue(flight, "departure") || "Giờ đi chưa rõ"} → {flightValue(flight, "arrival") || "Giờ đến chưa rõ"}</p>
              <p className="mt-1 text-xs text-stone-500">{[flightValue(flight, "duration"), formatStops(flight.stops)].filter(Boolean).join(" · ")}</p>
            </div>
          ))}
        </div>
      ) : null}

      <a href={result?.search_url || googleFlightsUrl} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-jade underline">
        Mở Google Flights để xem và đặt vé <ExternalLink className="h-4 w-4" />
      </a>
    </form>
  );
}

function flightStatusMessage(result: FlightSearchResult) {
  if (result.status === "ok" && result.flights.length) return `Đã nhận ${result.flights.length} lựa chọn live từ fast-flights. Giá có thể thay đổi khi mở nhà cung cấp.`;
  if (result.status === "ok") return "fast-flights chưa trả về chuyến bay phù hợp. Hãy kiểm tra trực tiếp trên Google Flights.";
  return "Nguồn live chưa phản hồi. Hãy mở Google Flights để kiểm tra giá thực tế.";
}

function flightValue(flight: Record<string, unknown>, ...keys: string[]) {
  for (const key of keys) {
    const value = flight[key];
    if (typeof value === "string" || typeof value === "number") return String(value);
  }
  return "";
}

function formatStops(value: unknown) {
  const stops = Number(value);
  if (!Number.isFinite(stops)) return "";
  return stops === 0 ? "Bay thẳng" : `${stops} điểm dừng`;
}

function WorkflowStep({ number, title, description }: { number: string; title: string; description: string }) {
  return (
    <div className="flex gap-3 rounded-xl border border-stone-200 bg-[#fffaf2] p-3">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-red-50 text-sm font-bold text-[#b83224]">{number}</span>
      <div>
        <p className="font-semibold">{title}</p>
        <p className="text-sm leading-5 text-stone-500">{description}</p>
      </div>
    </div>
  );
}

function SelectField({ label: title, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: [string, string][] }) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{title}</span>
      <select className="h-11 rounded-xl border border-stone-300 bg-white px-3" value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map(([optionValue, label]) => (
          <option key={optionValue} value={optionValue}>{label}</option>
        ))}
      </select>
    </label>
  );
}

function NumberField({ label: title, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (value: number) => void }) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{title}</span>
      <input
        className="h-11 rounded-xl border border-stone-300 bg-white px-3"
        type="number"
        min={min}
        max={max}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

function SummaryStrip({ recommendations, selectedCount, pack }: { recommendations: Recommendation[]; selectedCount: number; pack?: Pack }) {
  return (
    <section className="grid gap-3 md:grid-cols-3">
      <Metric icon={MapPin} label="Điểm đến" value={recommendations.length ? `${recommendations.length} gợi ý` : "Chưa tạo"} />
      <Metric icon={ShieldAlert} label="Cần kiểm tra" value={pack ? `${Object.keys(pack.sections).length} mục` : "Sẵn sàng"} />
      <Metric icon={Clipboard} label="Đang chọn" value={`${selectedCount} lịch trình`} />
    </section>
  );
}

function Metric({ icon: Icon, label: title, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-stone-200 bg-white p-4 shadow-panel">
      <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-teal-50 text-jade">
        <Icon className="h-5 w-5" />
      </span>
      <div className="min-w-0">
        <p className="text-sm text-stone-500">{title}</p>
        <p className="truncate text-lg font-bold">{value}</p>
      </div>
    </div>
  );
}

function DestinationCard({ item, selected, onToggle }: { item: Recommendation; selected: boolean; onToggle: () => void }) {
  const image = destinationImages[item.destination_id] ?? destinationImages.beijing;
  return (
    <article className={`overflow-hidden rounded-xl border bg-white shadow-panel transition ${selected ? "border-[#c73524]" : "border-stone-200"}`}>
      <button type="button" onClick={onToggle} className="block min-h-0 w-full text-left">
        <div className="relative h-44 bg-cover bg-center" style={{ backgroundImage: `url(${image})` }}>
          <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/10 to-transparent" />
          <span className="absolute right-3 top-3 grid h-9 w-9 place-items-center rounded-full bg-white/90 text-[#c73524]">
            {selected ? <Check className="h-5 w-5" /> : <Heart className="h-5 w-5" />}
          </span>
          <div className="absolute bottom-3 left-3 right-3 text-white">
            <h3 className="text-xl font-bold">{item.name}</h3>
            <p className="text-sm text-white/85">{item.region}</p>
          </div>
        </div>
        <div className="grid gap-3 p-4">
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-saffron">{item.season_best}</span>
            <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-jade">{difficultyLabel(item.difficulty)}</span>
          </div>
          <p className="text-sm font-semibold">{item.budget_band_vnd}</p>
          <ul className="grid gap-1 text-sm text-stone-600">
            {item.reasons.slice(0, 2).map((reason) => (
              <li key={reason} className="flex gap-2">
                <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-[#c73524]" />
                <span>{reason}</span>
              </li>
            ))}
          </ul>
          {item.warning ? (
            <p className="rounded-lg bg-orange-50 px-3 py-2 text-sm text-coral">{item.warning}</p>
          ) : null}
        </div>
      </button>
    </article>
  );
}

function PackSection({ sectionName, section }: { sectionName: string; section: unknown }) {
  if (!section) {
    return <div className="p-5 text-sm text-stone-500">Chưa có nội dung cho mục này.</div>;
  }

  const data = section as Record<string, unknown>;
  if (sectionName === "overview") return <OverviewSection section={data} />;
  if (sectionName === "weather") return <WeatherSection section={data} />;
  if (sectionName === "visa") return <ChecklistSection section={data} tone="red" />;
  if (sectionName === "payment") return <ChecklistSection section={data} tone="teal" />;
  if (sectionName === "internet") return <ChecklistSection section={data} tone="amber" />;
  if (sectionName === "sources_to_verify") return <SourcesSection section={data} />;
  return <FallbackSection section={data} />;
}

function OverviewSection({ section }: { section: Record<string, unknown> }) {
  const destinations = asStringArray(section.destinations);
  const notes = asStringArray(section.notes);
  const numbers = objectValue(section.planning_numbers);
  return (
    <div className="grid gap-5 p-5">
      <div className="grid gap-3 md:grid-cols-4">
        <InfoTile label="Khởi hành" value={text(section.origin)} />
        <InfoTile label="Điểm đến" value={destinations.join(", ") || "Chưa chọn"} />
        <InfoTile label="Thời lượng" value={`${text(section.duration_days)} ngày`} />
        <InfoTile label="Số người" value={`${text(section.party_size)} người`} />
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <InfoTile label="Ngân sách/ngày" value={text(numbers.daily_budget_vnd)} />
        <InfoTile label="Tổng/người" value={text(numbers.trip_budget_per_person_vnd)} />
        <InfoTile label="Tổng nhóm" value={text(numbers.trip_budget_group_vnd)} />
        <InfoTile label="Vé bay quốc tế" value={text(numbers.international_flight_vnd)} />
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="rounded-xl border border-stone-200 bg-[#fffaf2] p-4">
          <p className="text-sm font-semibold text-[#b83224]">Tóm tắt chuyến đi</p>
          <h3 className="mt-2 text-2xl font-bold">{destinations[0] || "Trung Quốc"}</h3>
          <p className="mt-2 text-sm leading-6 text-stone-600">
            Chuyến đi {text(section.travel_purpose).toLowerCase()} cho nhóm {text(section.party_size)} người, phù hợp với hồ sơ {text(section.experience_level).toLowerCase()}.
          </p>
        </div>
        <div className="rounded-xl border border-teal-100 bg-teal-50 p-4">
          <div className="flex items-center gap-2 text-jade">
            <Check className="h-5 w-5" />
            <h3 className="font-bold">Ghi chú quan trọng</h3>
          </div>
          <BulletList items={notes} />
        </div>
      </div>
    </div>
  );
}

function WeatherSection({ section }: { section: Record<string, unknown> }) {
  const forecast = objectValue(section.live_forecast);
  const seasonal = objectValue(section.seasonal_range);
  const minTemp = forecast.temperature_min_c ?? seasonal.temperature_min_c;
  const maxTemp = forecast.temperature_max_c ?? seasonal.temperature_max_c;
  const rain = forecast.rain_probability_pct ?? seasonal.rain_probability_pct;
  return (
    <div className="grid gap-5 p-5">
      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="rounded-xl border border-stone-200 bg-[#fffaf2] p-4">
          <p className="text-sm font-semibold text-[#b83224]">Tháng {text(section.month)}</p>
          <h3 className="mt-2 text-2xl font-bold">{text(section.title) || "Thời tiết và hành lý"}</h3>
          <p className="mt-2 text-sm leading-6 text-stone-600">{text(section.summary)}</p>
        </div>
        <div className="rounded-xl border border-teal-100 bg-teal-50 p-4">
          <p className="text-sm font-semibold text-jade">Quan sát thời tiết</p>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <InfoTile label="Điểm đến" value={text(forecast.destination) || "Theo lịch trình"} compact />
            <InfoTile label="Mưa" value={rain !== undefined ? `${text(rain)}%` : "Kiểm tra sát ngày"} compact />
            <InfoTile label="Nhiệt thấp" value={minTemp !== undefined ? `${text(minTemp)}°C` : "Theo mùa"} compact />
            <InfoTile label="Nhiệt cao" value={maxTemp !== undefined ? `${text(maxTemp)}°C` : "Theo mùa"} compact />
          </div>
          {seasonal.label ? <p className="mt-3 text-sm leading-6 text-jade">{text(seasonal.label)}</p> : null}
        </div>
      </div>
      <Panel title="Hành lý nên chuẩn bị" items={asStringArray(section.packing)} />
    </div>
  );
}

function ChecklistSection({ section, tone }: { section: Record<string, unknown>; tone: "red" | "teal" | "amber" }) {
  const content = asStringArray(section.content);
  const riskNotes = asStringArray(section.risk_notes);
  const disclaimer = text(section.disclaimer);
  const source = objectValue(section.source);
  const sources = asObjectArray(section.sources);
  const metrics = objectValue(section.key_metrics);
  const toneClass = tone === "red" ? "border-red-100 bg-red-50 text-[#b83224]" : tone === "teal" ? "border-teal-100 bg-teal-50 text-jade" : "border-amber-100 bg-amber-50 text-saffron";

  return (
    <div className="grid gap-5 p-5">
      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="rounded-xl border border-stone-200 bg-white p-4">
          <p className="text-sm font-semibold text-[#b83224]">{section.needs_human_review ? "Cần kiểm tra trước khi dùng" : "Đã sẵn sàng"}</p>
          <h3 className="mt-2 text-2xl font-bold">{text(section.title)}</h3>
          <BulletList items={content} />
        </div>
        <div className={`rounded-xl border p-4 ${toneClass}`}>
          <ShieldAlert className="h-6 w-6" />
          <h3 className="mt-3 font-bold">Lưu ý an toàn</h3>
          <p className="mt-2 text-sm leading-6">{disclaimer || "Cần xác minh thông tin quan trọng trước khi sử dụng."}</p>
        </div>
      </div>
      {Object.keys(metrics).length ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {Object.entries(metrics).map(([key, value]) => (
            <InfoTile key={key} label={label(key)} value={text(value)} />
          ))}
        </div>
      ) : null}
      {riskNotes.length ? <Panel title="Điểm cần chú ý" items={riskNotes} /> : null}
      <SourceSummary source={source} sources={sources} />
    </div>
  );
}

function AgentWorkflow({ trace }: { trace: unknown }) {
  const data = objectValue(trace);
  const workers = asObjectArray(data.workers);
  const enabled = data.enabled !== false && (workers.length > 0 || Boolean(data.model));
  const totalSteps = workers.reduce((sum, worker) => sum + Number(worker.tool_steps || 0), 0);
  return (
    <div className="border-b border-stone-200 bg-stone-50 p-4">
      <div className="grid gap-3 md:grid-cols-4">
        <InfoTile label="Agent" value={enabled ? "Đã chạy" : "Chưa bật"} compact />
        <InfoTile label="Workers" value={enabled ? `${workers.length} worker` : "0 worker"} compact />
        <InfoTile label="Tool steps" value={`${totalSteps || Number(data.tool_steps || 0)} bước`} compact />
        <InfoTile label="Model" value={text(data.model) || "Chưa cấu hình"} compact />
      </div>
      <div className="mt-3 rounded-xl border border-stone-200 bg-white p-3 text-sm text-stone-600">
        {enabled ? (
          <div className="flex flex-wrap gap-2">
            {workers.map((worker, index) => (
              <span key={`${text(worker.agent)}-${index}`} className="rounded-full bg-teal-50 px-3 py-1 font-medium text-jade">
                {text(worker.agent)} · {text(worker.tool_steps)} tool step
              </span>
            ))}
          </div>
        ) : (
          <span>Multi-agent chưa chạy trong phiên này. Bật `ABOARD_AI_ENABLED=1` và cấu hình `OPENROUTER_API_KEY` để supervisor/worker agents gọi tool rồi mới kết luận.</span>
        )}
      </div>
    </div>
  );
}

function SourcesSection({ section }: { section: Record<string, unknown> }) {
  const items = asObjectArray(section.items);
  return (
    <div className="grid gap-4 p-5">
      <div>
        <p className="text-sm font-semibold text-[#b83224]">Nguồn kiểm chứng</p>
        <h3 className="mt-1 text-2xl font-bold">Các nguồn nên đối chiếu trước chuyến đi</h3>
      </div>
      <div className="grid gap-3">
        {items.map((item, index) => (
          <a key={`${text(item.title)}-${index}`} href={text(item.url)} target="_blank" rel="noreferrer" className="rounded-xl border border-stone-200 bg-white p-4 transition hover:border-[#b83224]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="font-bold">{text(item.title)}</p>
                <p className="mt-1 break-all text-sm text-jade">{text(item.url)}</p>
              </div>
              <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-600">{label(text(item.risk_level))}</span>
            </div>
            <p className="mt-2 text-sm text-stone-500">Cập nhật: {formatDate(text(item.last_checked_at))} · Độ tin cậy: {label(text(item.confidence))}</p>
          </a>
        ))}
      </div>
    </div>
  );
}

function FallbackSection({ section }: { section: Record<string, unknown> }) {
  const visibleEntries = Object.entries(section).filter(([key]) => !["_usage", "_model", "_cost", "agent_observations", "source_id"].includes(key));
  return (
    <div className="grid gap-4 p-5">
      {visibleEntries.map(([key, value]) => (
        <div key={key} className="rounded-xl border border-stone-200 bg-white p-4">
          <h3 className="text-sm font-semibold text-[#b83224]">{label(key)}</h3>
          <ValueView value={value} />
        </div>
      ))}
    </div>
  );
}

function InfoTile({ label: title, value, compact = false }: { label: string; value: string; compact?: boolean }) {
  return (
    <div className={`rounded-xl border border-stone-200 bg-white ${compact ? "p-3" : "p-4"}`}>
      <p className="text-xs font-semibold uppercase text-stone-500">{title}</p>
      <p className={`mt-1 font-bold ${compact ? "text-sm" : "text-lg"}`}>{value || "Chưa có"}</p>
    </div>
  );
}

function Panel({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="rounded-xl border border-stone-200 bg-white p-4">
      <h3 className="font-bold">{title}</h3>
      <BulletList items={items} />
    </div>
  );
}

function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="mt-3 grid gap-2 text-sm leading-6 text-stone-700">
      {items.map((item) => (
        <li key={item} className="flex gap-2">
          <Check className="mt-1 h-4 w-4 shrink-0 text-jade" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

function SourceSummary({ source, sources }: { source: Record<string, unknown>; sources: Record<string, unknown>[] }) {
  const allSources = sources.length ? sources : source.title ? [source] : [];
  if (!allSources.length) return null;
  return (
    <div className="rounded-xl border border-stone-200 bg-stone-50 p-4">
      <p className="text-sm font-semibold text-stone-700">Nguồn tham khảo</p>
      <div className="mt-3 grid gap-2">
        {allSources.map((item, index) => (
          <a key={`${text(item.title)}-${index}`} href={text(item.url)} target="_blank" rel="noreferrer" className="text-sm font-medium text-jade underline">
            {text(item.title) || text(item.url)}
          </a>
        ))}
      </div>
    </div>
  );
}

function ValueView({ value }: { value: unknown }) {
  if (Array.isArray(value)) {
    return (
      <ul className="grid gap-2">
        {value.map((item, index) => (
          <li key={index} className="rounded-lg border border-stone-200 bg-stone-50 p-3 text-sm">
            <ValueView value={item} />
          </li>
        ))}
      </ul>
    );
  }

  if (value && typeof value === "object") {
    return (
      <div className="grid gap-2">
        {Object.entries(value as Record<string, unknown>).map(([key, child]) => (
          <div key={key} className="grid gap-1 text-sm">
            <span className="font-medium text-stone-700">{label(key)}</span>
            <ValueView value={child} />
          </div>
        ))}
      </div>
    );
  }

  return <p className="mt-2 text-sm leading-6 text-stone-700">{String(value)}</p>;
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((item) => (typeof item === "string" ? item : text(item))).filter(Boolean);
}

function asObjectArray(value: unknown): Record<string, unknown>[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object" && !Array.isArray(item));
}

function objectValue(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function text(value: unknown): string {
  if (value === undefined || value === null) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map(text).filter(Boolean).join(", ");
  if (typeof value === "object") return "";
  return String(value);
}

function formatDate(value: string) {
  if (!value) return "Chưa rõ";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("vi-VN");
}

function ActionButton({ icon: Icon, label: title, onClick }: { icon: LucideIcon; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="inline-flex items-center justify-center gap-2 rounded-full border border-stone-300 bg-white px-3 py-2 text-sm font-medium transition hover:border-stone-500">
      <Icon className="h-4 w-4" />
      {title}
    </button>
  );
}

function StatusBox({ status }: { status: string }) {
  return (
    <div className="flex gap-2 rounded-xl border border-teal-100 bg-teal-50 px-3 py-2 text-sm text-jade">
      <Check className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{status}</span>
    </div>
  );
}

function EmptyState() {
  return (
    <section className="grid min-h-[220px] place-items-center rounded-xl border border-dashed border-stone-300 bg-white p-6 text-center shadow-panel">
      <div className="max-w-md">
        <Sparkles className="mx-auto h-9 w-9 text-jade" />
        <h2 className="mt-3 text-2xl font-bold">Bắt đầu bằng hồ sơ chuyến đi</h2>
        <p className="mt-2 text-stone-600">Chọn tháng, số ngày, sở thích và mục đích chuyến đi để nhận gợi ý điểm đến cùng checklist chuẩn bị phù hợp.</p>
      </div>
    </section>
  );
}

function difficultyLabel(value: Recommendation["difficulty"]) {
  return value === "easy" ? "Dễ đi" : value === "medium" ? "Cần chuẩn bị" : "Khó";
}

function label(value: string) {
  const labels: Record<string, string> = {
    overview: "Tổng quan",
    weather: "Weather",
    documents: "Giấy tờ",
    visa: "Visa",
    payment: "Payment",
    internet: "Internet",
    booking: "Đặt dịch vụ",
    travel_tools: "Công cụ du lịch",
    translation: "Dịch thuật",
    offline_maps: "Bản đồ offline",
    sources_to_verify: "Nguồn",
    packing: "Hành lý",
    safety: "An toàn",
    timeline: "Lịch trình",
    estimated_budget: "Ngân sách",
    recommended_submit_before_days: "Nộp trước",
    document_photo_count: "Số ảnh",
    passport_validity_buffer_months: "Hộ chiếu còn hạn",
    manual_check_required: "Cần kiểm tra tay",
    cash_reserve_cny: "Tiền mặt dự phòng",
    cash_reserve_vnd: "Quy đổi dự phòng",
    wallet_count: "Ví điện tử",
    backup_card_count: "Thẻ dự phòng",
    rate_used_cny_vnd: "Tỷ giá dùng",
    recommended_esim_data: "Dung lượng eSIM",
    daily_data_buffer: "Data mỗi ngày",
    must_install_before_departure: "App cần cài",
    offline_download_time: "Tải offline",
    high: "Rủi ro cao",
    medium: "Rủi ro vừa",
    low: "Rủi ro thấp",
    confirmed: "Đã xác nhận",
    likely: "Có khả năng",
    unverified: "Cần xác minh",
    must_do: "Việc cần làm",
    note: "Ghi chú",
    reason: "Lý do",
    source: "Nguồn",
    status: "Trạng thái",
    items: "Danh sách"
  };
  return labels[value] ?? value.replace(/_/g, " ");
}
