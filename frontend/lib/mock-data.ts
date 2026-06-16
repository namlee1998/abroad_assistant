import type { Pack, Recommendation, TripProfileInput, ReviewItem } from "@/lib/api";

export const MOCK_PROFILE_ID = "00000000-0000-4000-8000-000000000001";
export const MOCK_PACK_ID = "00000000-0000-4000-8000-000000000101";

export type TravelServiceModule = {
  id: "booking" | "translation" | "payment" | "map";
  title: string;
  subtitle: string;
  summary: string;
  items: Array<Record<string, string>>;
  checklist: string[];
};

export const travelServiceModules: TravelServiceModule[] = [
  {
    id: "booking",
    title: "Đặt dịch vụ",
    subtitle: "Vé bay, khách sạn, tour",
    summary: "Kiểm tra chuyến bay theo ngày đi thực tế, sau đó chuẩn bị khu lưu trú và lịch trình tại điểm đến.",
    items: [
      {
        type: "Khu lưu trú gợi ý",
        title: "People's Square / Nanjing Road",
        detail: "Gần metro, dễ đi bộ ăn uống, phù hợp nhóm lần đầu",
        status: "Ưu tiên hoàn hủy miễn phí"
      },
      {
        type: "Lịch trình tham khảo",
        title: "Tô Châu cổ trấn + vườn cổ",
        detail: "Đón tại trung tâm, có hotline tiếng Anh",
        status: "Xác nhận điểm đón trước khi đặt"
      }
    ],
    checklist: ["Kiểm tra tên hộ chiếu trùng booking", "Lưu địa chỉ khách sạn bằng tiếng Trung", "Chụp mã đặt chỗ và hotline nhà cung cấp"]
  },
  {
    id: "translation",
    title: "Dịch thuật",
    subtitle: "Từ điển CC-CEDICT offline",
    summary: "Tra chữ Hán, pinyin hoặc nghĩa tiếng Anh từ file CC-CEDICT local trên backend.",
    items: [],
    checklist: ["Tải gói Trung - Việt offline", "Lưu địa chỉ khách sạn bằng chữ Hán", "Chụp màn hình câu quan trọng trước khi bay"]
  },
  {
    id: "payment",
    title: "Thanh toán",
    subtitle: "Alipay, WeChat Pay, tiền mặt",
    summary: "Kế hoạch thanh toán nhiều lớp để tránh phụ thuộc vào một ví hoặc một thẻ duy nhất trong chuyến đi.",
    items: [
      {
        type: "Alipay",
        title: "Ví chính",
        detail: "Liên kết thẻ quốc tế, bật xác thực và thử giao dịch nhỏ",
        price: "Hạn mức tùy ngân hàng",
        status: "Chuẩn bị trước chuyến đi"
      },
      {
        type: "WeChat Pay",
        title: "Ví dự phòng",
        detail: "Hữu ích cho cửa hàng nhỏ, taxi và chuyển tiền tại chỗ",
        price: "Cần xác thực tài khoản",
        status: "Kiểm tra trước khi đi"
      },
      {
        type: "Tiền mặt",
        title: "Dự phòng CNY",
        detail: "Dùng khi ví lỗi, cửa hàng không nhận thẻ hoặc cần đặt cọc",
        price: "500-1.000 CNY/nhóm",
        status: "Mang mệnh giá nhỏ"
      }
    ],
    checklist: ["Không lưu số thẻ trong chatbot", "Bật roaming/SMS OTP cho ngân hàng", "Giữ một thẻ vật lý tách khỏi ví chính"]
  },
  {
    id: "map",
    title: "Bản đồ",
    subtitle: "Địa chỉ điểm hẹn, offline map",
    summary: "Bản đồ điểm quan trọng cho ngày đầu: sân bay, khách sạn, metro, điểm đón tour và khu ăn uống gần nhất.",
    items: [
      {
        type: "Sân bay",
        title: "Shanghai Pudong International Airport",
        detail: "上海浦东国际机场 - lưu terminal và quầy đổi SIM/eSIM",
        price: "45-60 phút vào trung tâm",
        status: "Đi metro hoặc taxi chính thức"
      },
      {
        type: "Khách sạn",
        title: "People's Square",
        detail: "人民广场 - khu dễ nối metro line 1, 2, 8",
        price: "Trung tâm Thượng Hải",
        status: "Lưu địa chỉ tiếng Trung"
      },
      {
        type: "Điểm hẹn tour",
        title: "Nanjing Road Pedestrian Street",
        detail: "南京路步行街 - điểm hẹn dễ nhận diện",
        price: "10 phút đi bộ từ metro",
        status: "Có mặt sớm 15 phút"
      }
    ],
    checklist: ["Lưu khách sạn và sân bay vào app bản đồ", "Tải vùng offline trước khi bay", "Chụp màn hình tuyến metro ngày đầu"]
  }
];

export function mockRecommendations(profile?: Partial<TripProfileInput>): Recommendation[] {
  const month = profile?.month || 10;
  const checkedAt = new Date().toISOString();
  return [
    {
      destination_id: "shanghai_suzhou",
      name: "Thượng Hải + Tô Châu",
      region: "Đông Nam",
      reasons: [
        "Phù hợp cho người muốn kết hợp đô thị hiện đại, ẩm thực và phố cổ ven sông.",
        "Có nhiều lựa chọn khách sạn gần metro và tour trong ngày.",
        "Dễ ghép lịch 4-6 ngày cho nhóm đi lần đầu."
      ],
      season_best: "Tháng 3-5 và 10-11",
      warning: month === 10 ? "Gần kỳ nghỉ Quốc khánh, nên tránh 1-7/10 nếu ưu tiên lịch trình nhẹ." : null,
      difficulty: "easy",
      budget_band_vnd: "2.340.000-3.420.000 VND/ngày/người",
      estimated_transport_vnd: "4-8 tr VND khứ hồi từ Việt Nam",
      pricing_source: "internal://pricing-reference",
      pricing_checked_at: checkedAt,
      source_ids: ["00000000-0000-4000-8000-000000010001"],
      confidence: "likely"
    },
    {
      destination_id: "chengdu",
      name: "Thành Đô",
      region: "Tây Nam",
      reasons: [
        "Nhịp đi chậm, ẩm thực rõ nét và dễ thêm hoạt động quanh Tứ Xuyên.",
        "Phù hợp nhóm thích ăn uống, văn hóa và lịch trình không quá căng."
      ],
      season_best: "Tháng 3-6 và 9-11",
      warning: null,
      difficulty: "easy",
      budget_band_vnd: "1.550.000-2.520.000 VND/ngày/người",
      estimated_transport_vnd: "3-7 tr VND khứ hồi từ Việt Nam",
      pricing_source: "internal://pricing-reference",
      pricing_checked_at: checkedAt,
      source_ids: ["00000000-0000-4000-8000-000000010001"],
      confidence: "likely"
    },
    {
      destination_id: "beijing",
      name: "Bắc Kinh",
      region: "Bắc",
      reasons: [
        "Nhiều di sản lớn, giao thông công cộng rõ ràng và hợp người đi lần đầu.",
        "Cần đặt vé tham quan sớm cho các điểm nổi tiếng."
      ],
      season_best: "Tháng 4-5 và 9-10",
      warning: month === 10 ? "Tuần đầu tháng 10 rất đông, nên đặt dịch vụ sớm hoặc đổi ngày." : null,
      difficulty: "easy",
      budget_band_vnd: "1.870.000-2.810.000 VND/ngày/người",
      estimated_transport_vnd: "4-8 tr VND khứ hồi từ Việt Nam",
      pricing_source: "internal://pricing-reference",
      pricing_checked_at: checkedAt,
      source_ids: ["00000000-0000-4000-8000-000000010001"],
      confidence: "likely"
    }
  ];
}

export function mockPack(profile?: Partial<TripProfileInput>, destinationIds: string[] = ["shanghai_suzhou"]): Pack {
  const recommendations = mockRecommendations(profile);
  const selected = recommendations.filter((item) => destinationIds.includes(item.destination_id));
  const destinations = selected.length ? selected.map((item) => item.name) : [recommendations[0].name];
  const now = new Date().toISOString();
  const source = {
    source_id: "00000000-0000-4000-8000-000000020001",
    title: "Aboard travel knowledge base",
    url: "internal://travel-knowledge-base",
    source_type: "curated",
    last_checked_at: now,
    risk_level: "medium",
    confidence: "unverified"
  };

  return {
    pack_id: MOCK_PACK_ID,
    profile_id: MOCK_PROFILE_ID,
    export_status: "ready",
    generated_at: now,
    sources: [source],
    sections: {
      overview: {
        title: "Tổng quan chuyến đi",
        origin: originLabel(profile?.origin_city || "hanoi"),
        destinations,
        duration_days: profile?.duration_days || 5,
        party_size: profile?.party_size || 2,
        travel_purpose: purposeLabel(profile?.travel_purpose || "tourism"),
        experience_level: profile?.experience_level === "returning" ? "Đã từng đi" : "Lần đầu",
        notes: [
          "Nội dung tham khảo giúp bạn chuẩn bị nhanh trước chuyến đi.",
          "Cần xác minh lại visa, thanh toán, app và dịch vụ đặt chỗ trước khi dùng thật."
        ]
      },
      weather: {
        title: "Thời tiết và hành lý",
        month: profile?.month || 10,
        summary: "Mùa thu thường dễ đi, nhiệt độ vừa phải; vẫn nên chuẩn bị áo khoác nhẹ và giày đi bộ.",
        live_forecast: { source: "internal://weather-reference", checked_at: now, note: "Dự báo chi tiết nên được kiểm tra lại sát ngày đi." },
        packing: ["Giày đi bộ êm", "Sạc dự phòng", "Hộ chiếu bản photo", "Áo khoác nhẹ", "Thuốc cá nhân có nhãn rõ"]
      },
      visa: {
        title: "Visa checklist",
        content: [
          "Chuẩn bị hộ chiếu, ảnh, lịch trình, booking tham khảo và form theo yêu cầu trung tâm tiếp nhận.",
          "Không có đảm bảo được cấp visa; cần xác minh với CVASC/lãnh sự trước khi nộp.",
          "Không lưu hộ chiếu hoặc ảnh giấy tờ trong chatbot."
        ],
        confidence: "unverified",
        disclaimer: "Thông tin chỉ để tham khảo, cần kiểm tra nguồn chính thức.",
        needs_human_review: true
      },
      payment: {
        title: "Thanh toán",
        content: [
          "Chuẩn bị Alipay và WeChat Pay trước chuyến đi.",
          "Liên kết thẻ quốc tế và thử giao dịch nhỏ nếu có thể.",
          "Mang thêm CNY tiền mặt dự phòng."
        ],
        disclaimer: "Khả dụng thanh toán phụ thuộc app, ngân hàng và merchant.",
        needs_human_review: true
      },
      booking: {
        title: "Vé máy bay, khách sạn và tour",
        content: [
          "So sánh ít nhất 2-3 nguồn trước khi thanh toán.",
          "Kiểm tra hoàn/hủy, hành lý, giờ bay, địa chỉ khách sạn và phụ phí tour.",
          "Aboard không tự đặt hoặc tự thanh toán thay người dùng."
        ],
        flight_checklist: ["Chụp mã đặt chỗ", "Kiểm tra hành lý", "Kiểm tra sân bay đến và giờ nối chuyến"],
        hotel_checklist: ["Lưu tên khách sạn tiếng Trung", "Kiểm tra khách sạn nhận khách nước ngoài", "Ưu tiên hoàn hủy linh hoạt"],
        tour_checklist: ["Xác nhận điểm đón", "Xác nhận ngôn ngữ hướng dẫn", "Lưu hotline nhà điều hành"],
        integration_targets: [
          { type: "flight", status: "Sẵn sàng cấu hình" },
          { type: "hotel", status: "Sẵn sàng cấu hình" },
          { type: "tour", status: "Sẵn sàng cấu hình" }
        ],
        search_url: "https://www.google.com/search?q=china+flight+hotel+tour",
        disclaimer: "Checklist và tìm kiếm không thay thế thông tin nhà cung cấp.",
        needs_human_review: true
      },
      internet: {
        title: "Internet và app cần cài",
        content: ["Cài VPN/eSIM trước khi đi.", "Chuẩn bị Alipay, WeChat, Didi, 12306, Amap/Gaode Maps và app dịch.", "Tắt VPN khi dùng ví điện tử nếu app yêu cầu."],
        needs_human_review: true
      },
      travel_tools: {
        title: "Dịch thuật, thanh toán và bản đồ offline",
        translation: ["Tải gói tiếng Trung offline.", "Lưu câu hỏi đường, hỏi hóa đơn, dị ứng thực phẩm và địa chỉ khách sạn."],
        payment: ["Chuẩn bị ví điện tử và tiền mặt dự phòng.", "Không nhập số thẻ hoặc giấy tờ vào chatbot."],
        offline_maps: ["Lưu khách sạn, sân bay, ga tàu và điểm hẹn tour.", "Tải khu vực offline nếu app hỗ trợ."],
        recommended_apps: ["Baidu Translate", "Alipay", "WeChat", "Amap/Gaode Maps", "Didi", "12306"],
        needs_human_review: true
      },
      sources_to_verify: {
        title: "Nguồn cần xác minh",
        items: [source]
      }
    }
  };
}

export function mockReviewQueue(): ReviewItem[] {
  return [
    {
      pack_id: MOCK_PACK_ID,
      profile_id: MOCK_PROFILE_ID,
      section: "booking",
      title: "Vé máy bay, khách sạn và tour",
      confidence: "unverified",
      reason: "Booking checklist cần người vận hành kiểm tra trước khi phát hành.",
      generated_at: new Date().toISOString()
    },
    {
      pack_id: MOCK_PACK_ID,
      profile_id: MOCK_PROFILE_ID,
      section: "travel_tools",
      title: "Dịch thuật, thanh toán và bản đồ offline",
      confidence: "unverified",
      reason: "Khả dụng app và thanh toán có thể thay đổi theo thời điểm.",
      generated_at: new Date().toISOString()
    }
  ];
}

export function renderMockText(pack: Pack): string {
  return Object.values(pack.sections)
    .map((section: any) => {
      const title = section.title || "Mục";
      const lines = [title];
      Object.entries(section).forEach(([key, value]) => {
        if (key === "title") return;
        if (Array.isArray(value)) {
          lines.push(...value.map((item) => `- ${typeof item === "string" ? item : JSON.stringify(item)}`));
        } else if (typeof value === "object" && value !== null) {
          lines.push(`- ${key}: ${JSON.stringify(value)}`);
        } else {
          lines.push(`- ${key}: ${String(value)}`);
        }
      });
      return lines.join("\n");
    })
    .join("\n\n");
}

function originLabel(value: TripProfileInput["origin_city"]) {
  return { hanoi: "Hà Nội", hcm: "TP. Hồ Chí Minh", danang: "Đà Nẵng" }[value];
}

function purposeLabel(value: TripProfileInput["travel_purpose"]) {
  return { tourism: "Du lịch", family_visit: "Thăm thân", business: "Công việc / hội nghị" }[value];
}
