import { MOCK_PACK_ID, MOCK_PROFILE_ID, mockPack, mockRecommendations, mockReviewQueue, renderMockText } from "@/lib/mock-data";

export type TripProfileInput = {
  month: number;
  duration_days: number;
  party_size: number;
  interests: string[];
  experience_level: "first_time" | "returning";
  travel_purpose: "tourism" | "family_visit" | "business";
  marriage_cert_history: boolean;
  origin_city: "hanoi" | "hcm" | "danang";
};

export type Recommendation = {
  destination_id: string;
  name: string;
  region: string;
  reasons: string[];
  season_best: string;
  warning?: string | null;
  difficulty: "easy" | "medium" | "hard";
  budget_band_vnd: string;
  estimated_transport_vnd?: string | null;
  pricing_source?: string | null;
  pricing_checked_at?: string | null;
  source_ids: string[];
  confidence: "confirmed" | "likely" | "unverified";
};

export type Pack = {
  pack_id: string;
  profile_id: string;
  sections: Record<string, any>;
  sources: any[];
  export_status: "draft" | "ready" | "exported";
  generated_at: string;
};

export type ReviewItem = {
  pack_id: string;
  profile_id: string;
  section: string;
  title: string;
  confidence: string;
  reason: string;
  generated_at: string;
};

export type DictionaryEntry = {
  traditional: string;
  simplified: string;
  pinyin: string;
  pinyin_marks: string;
  definitions: string[];
};

export type FlightSearchResult = {
  status: "ok" | "disabled" | "unavailable";
  provider: string;
  message: string;
  search_url: string;
  flights: Array<Record<string, unknown>>;
};

let latestProfile: Partial<TripProfileInput> = {};
let latestDestinationIds: string[] = ["shanghai_suzhou"];

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {})
    }
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

function warnFallback(feature: string, error: unknown) {
  console.warn(`[Aboard fallback] ${feature}`, error);
}

export async function createProfile(payload: TripProfileInput) {
  latestProfile = payload;
  try {
    return await request<{ profile_id: string }>("/api/trip/profile", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  } catch (error) {
    warnFallback("create profile", error);
    return { profile_id: MOCK_PROFILE_ID };
  }
}

export async function getRecommendations(profileId: string) {
  try {
    return await request<{ recommendations: Recommendation[] }>("/api/recommendations", {
      method: "POST",
      body: JSON.stringify({ profile_id: profileId })
    });
  } catch (error) {
    warnFallback("recommendations", error);
    return { recommendations: mockRecommendations(latestProfile) };
  }
}

export async function generatePack(profileId: string, selectedDestinationIds: string[]) {
  latestDestinationIds = selectedDestinationIds;
  try {
    return await request<{ pack_id: string; status: string }>("/api/pack/generate", {
      method: "POST",
      body: JSON.stringify({ profile_id: profileId, selected_destination_ids: selectedDestinationIds })
    });
  } catch (error) {
    warnFallback("generate pack", error);
    return { pack_id: MOCK_PACK_ID, status: "ready" };
  }
}

export async function getPack(packId: string) {
  try {
    return await request<Pack>(`/api/pack/${packId}`);
  } catch (error) {
    warnFallback("get pack", error);
    return mockPack(latestProfile, latestDestinationIds);
  }
}

export async function getSharedPack(packId: string, token: string) {
  try {
    return await request<Pack>(`/api/pack/${packId}`, {
      headers: { "X-Share-Token": token }
    });
  } catch (error) {
    warnFallback("shared pack", error);
    return mockPack(latestProfile, latestDestinationIds);
  }
}

export function streamPack(packId: string, onSection: (section: string, content: any) => void, onDone: () => void, onError: (message: string) => void) {
  const events = new EventSource(`/api/pack/${packId}/stream`);
  events.addEventListener("section_ready", (event) => {
    const payload = JSON.parse((event as MessageEvent).data);
    onSection(payload.section, payload.content);
  });
  events.addEventListener("done", () => {
    events.close();
    onDone();
  });
  events.addEventListener("error", () => {
    events.close();
    if (packId === MOCK_PACK_ID) {
      const pack = mockPack(latestProfile, latestDestinationIds);
      Object.entries(pack.sections).forEach(([section, content]) => onSection(section, content));
      onDone();
      return;
    }
    onError("Không đọc được tiến trình streaming.");
  });
  return () => events.close();
}

export async function exportPack(packId: string, format: "text" | "pdf") {
  try {
    return await request<{ text?: string; download_url?: string }>(`/api/pack/${packId}/export`, {
      method: "POST",
      body: JSON.stringify({ format })
    });
  } catch (error) {
    warnFallback("export pack", error);
    const pack = mockPack(latestProfile, latestDestinationIds);
    return format === "text" ? { text: renderMockText(pack) } : { download_url: "" };
  }
}

export async function sharePack(packId: string) {
  try {
    return await request<{ share_url: string; expires_at: string }>(`/api/pack/${packId}/share`);
  } catch (error) {
    warnFallback("share pack", error);
    return { share_url: `/share/${MOCK_PACK_ID}#token=mock-share-token`, expires_at: new Date(Date.now() + 30 * 86400000).toISOString() };
  }
}

export async function revokeShare(packId: string) {
  try {
    return await request<{ status: string }>(`/api/pack/${packId}/share`, {
      method: "DELETE"
    });
  } catch (error) {
    warnFallback("revoke share", error);
    return { status: "revoked" };
  }
}

export async function sendFeedback(answerId: string, rating: "helpful" | "unhelpful" | "wrong_source", comment?: string) {
  try {
    return await request<{ feedback_id: string }>("/api/feedback", {
      method: "POST",
      body: JSON.stringify({ answer_id: answerId, rating, issue_type: rating === "wrong_source" ? "inaccurate" : "other", comment })
    });
  } catch (error) {
    warnFallback("feedback", error);
    return { feedback_id: "00000000-0000-4000-8000-000000000201" };
  }
}

export async function lookupDictionary(query: string) {
  return request<{ query: string; count: number; results: DictionaryEntry[] }>(`/api/dictionary/lookup?q=${encodeURIComponent(query)}&limit=12`);
}

export async function searchFlights(fromAirport: string, toAirport: string, departureDate: string, adults: number) {
  const params = new URLSearchParams({
    from_airport: fromAirport,
    to_airport: toAirport,
    departure_date: departureDate,
    adults: String(adults)
  });
  return request<FlightSearchResult>(`/api/flights/search?${params}`);
}

export async function getReviewQueue(adminToken: string) {
  try {
    return await request<{ items: ReviewItem[] }>("/api/review/queue", {
      headers: { "X-Admin-Token": adminToken }
    });
  } catch (error) {
    warnFallback("review queue", error);
    return { items: mockReviewQueue() };
  }
}

export async function updateReview(packId: string, section: string, status: "approved" | "rejected", reviewerNote?: string, adminToken?: string) {
  try {
    return await request<{ pack_id: string; section: string; status: string; reviewed_at: string }>(`/api/review/${packId}/${section}`, {
      method: "PATCH",
      headers: adminToken ? { "X-Admin-Token": adminToken } : undefined,
      body: JSON.stringify({ status, reviewer_note: reviewerNote })
    });
  } catch (error) {
    warnFallback("update review", error);
    return { pack_id: packId, section, status, reviewed_at: new Date().toISOString() };
  }
}
