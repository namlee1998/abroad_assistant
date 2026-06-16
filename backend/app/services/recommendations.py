from uuid import UUID

from app.core.schemas import RecommendationItem, TripProfile
from app.services.live_data import format_vnd_from_cny, get_cny_vnd_rate
from app.services.store import store


# Chi phí vé máy bay khứ hồi ước tính từng thành phố VN → TQ (đơn vị: triệu VND)
# Nguồn: ước tính trung bình từ Google Flights / Skyscanner, cập nhật 2025-2026
# Format: (thấp, cao) triệu VND
INTL_FLIGHT_VND: dict[str, dict[str, tuple[int, int]]] = {
    "hanoi": {
        "beijing":          (3_500_000, 6_500_000),
        "shanghai_suzhou":  (3_800_000, 7_000_000),
        "chengdu":          (3_200_000, 6_000_000),
        "zhangjiajie":      (4_000_000, 7_500_000),
        "xian":             (3_500_000, 6_500_000),
        "hainan":           (2_800_000, 5_500_000),
    },
    "hcm": {
        "beijing":          (5_000_000, 8_500_000),
        "shanghai_suzhou":  (4_500_000, 8_000_000),
        "chengdu":          (4_000_000, 7_000_000),
        "zhangjiajie":      (5_000_000, 8_500_000),
        "xian":             (4_500_000, 8_000_000),
        "hainan":           (3_500_000, 6_000_000),
    },
    "danang": {
        "beijing":          (4_500_000, 8_000_000),
        "shanghai_suzhou":  (4_200_000, 7_500_000),
        "chengdu":          (3_800_000, 6_500_000),
        "zhangjiajie":      (4_500_000, 8_000_000),
        "xian":             (4_200_000, 7_500_000),
        "hainan":           (3_000_000, 5_500_000),
    },
}

ORIGIN_LABELS = {
    "hanoi": "Hà Nội",
    "hcm": "TP. Hồ Chí Minh",
    "danang": "Đà Nẵng",
}


def _format_flight_vnd(low: int, high: int) -> str:
    def fmt(v: int) -> str:
        if v >= 1_000_000:
            return f"{v // 1_000_000:.0f} tr"
        return f"{v:,}".replace(",", ".")
    return f"{fmt(low)}-{fmt(high)} VND (khứ hồi)"


DESTINATIONS = [
    {
        "id": "beijing",
        "name": "Bắc Kinh",
        "region": "Bắc",
        "interests": {"culture", "city", "food"},
        "difficulty": "easy",
        "budget": "1.800.000-2.800.000",
        "budget_cny": (520, 780),
        "transport_cny": (250, 650),
        "lat": 39.9042,
        "lon": 116.4074,
        "best": "Tháng 4-5 và 9-10",
        "avoid_months": {1, 2, 10},
        "reason": "Nhiều di sản lớn, giao thông công cộng dễ dùng và phù hợp người đi lần đầu.",
    },
    {
        "id": "shanghai_suzhou",
        "name": "Thượng Hải + Tô Châu",
        "region": "Đông Nam",
        "interests": {"city", "food", "culture"},
        "difficulty": "easy",
        "budget": "2.200.000-3.400.000",
        "budget_cny": (650, 950),
        "transport_cny": (220, 700),
        "lat": 31.2304,
        "lon": 121.4737,
        "best": "Tháng 3-5 và 10-11",
        "avoid_months": {5, 10},
        "reason": "Cân bằng giữa đô thị hiện đại, ẩm thực và phố cổ ven sông.",
    },
    {
        "id": "chengdu",
        "name": "Thành Đô",
        "region": "Tây Nam",
        "interests": {"food", "culture", "nature"},
        "difficulty": "easy",
        "budget": "1.500.000-2.500.000",
        "budget_cny": (430, 700),
        "transport_cny": (180, 520),
        "lat": 30.5728,
        "lon": 104.0668,
        "best": "Tháng 3-6 và 9-11",
        "avoid_months": {7, 8},
        "reason": "Ẩm thực rõ nét, nhịp đi chậm và có thể ghé khu gấu trúc/quanh Tứ Xuyên.",
    },
    {
        "id": "zhangjiajie",
        "name": "Trương Gia Giới",
        "region": "Tây Nam",
        "interests": {"nature", "culture"},
        "difficulty": "medium",
        "budget": "1.700.000-2.700.000",
        "budget_cny": (480, 760),
        "transport_cny": (260, 720),
        "lat": 29.1171,
        "lon": 110.4792,
        "best": "Tháng 4-6 và 9-10",
        "avoid_months": {1, 2, 7, 8},
        "reason": "Cảnh quan núi đá ấn tượng, hợp với người ưu tiên thiên nhiên.",
    },
    {
        "id": "xian",
        "name": "Tây An",
        "region": "Tây Bắc",
        "interests": {"culture", "food"},
        "difficulty": "medium",
        "budget": "1.500.000-2.400.000",
        "budget_cny": (430, 680),
        "transport_cny": (180, 560),
        "lat": 34.3416,
        "lon": 108.9398,
        "best": "Tháng 4-5 và 9-10",
        "avoid_months": {1, 2, 7},
        "reason": "Điểm mạnh về lịch sử, ẩm thực đường phố và hành trình gọn cho 3-4 ngày.",
    },
    {
        "id": "hainan",
        "name": "Hải Nam",
        "region": "Hải Nam",
        "interests": {"nature", "food"},
        "difficulty": "easy",
        "budget": "2.000.000-3.200.000",
        "budget_cny": (580, 900),
        "transport_cny": (300, 850),
        "lat": 20.0444,
        "lon": 110.1999,
        "best": "Tháng 11-4",
        "avoid_months": {7, 8, 9},
        "reason": "Biển ấm áp, phù hợp nghỉ dưỡng và đồ ăn hải sản.",
    },
]


def _event_warning(month: int) -> str | None:
    warnings = {
        1: "Gần Tết Nguyên Đán: giá và lưu lượng di chuyển có thể tăng mạnh.",
        2: "Gần Tết Nguyên Đán: nên đặt vé/khách sạn sớm và tránh ngày cao điểm.",
        4: "Có Thanh Minh và mùa hoa: một số điểm tham quan đông hơn bình thường.",
        5: "Gần Tuần Vàng 1/5: booking khó, giá cao, điểm nổi tiếng rất đông.",
        10: "Gần Quốc Khánh 1-7/10: nên tránh nếu ưu tiên lịch trình nhẹ và giá tốt.",
    }
    return warnings.get(month)


def build_recommendations(profile: TripProfile) -> list[RecommendationItem]:
    source_id = _source("Curated China destination knowledge base")
    fx = get_cny_vnd_rate()
    origin = getattr(profile, "origin_city", "hanoi")
    origin_label = ORIGIN_LABELS.get(origin, "Hà Nội")
    scored = []
    interests = set(profile.interests)
    for destination in DESTINATIONS:
        score = len(interests & destination["interests"])
        if profile.experience_level == "first_time" and destination["difficulty"] == "easy":
            score += 1
        if profile.month in destination["avoid_months"]:
            score -= 1
        scored.append((score, destination))

    event_warning = _event_warning(profile.month)
    result = []
    for _, destination in sorted(scored, key=lambda row: row[0], reverse=True)[:5]:
        warning = event_warning
        if profile.month in destination["avoid_months"]:
            warning = f"{warning + ' ' if warning else ''}Tháng này không phải lựa chọn tối ưu cho {destination['name']}."

        dest_id = destination["id"]
        flight_range = INTL_FLIGHT_VND.get(origin, INTL_FLIGHT_VND["hanoi"]).get(dest_id)
        flight_label = (
            f"{_format_flight_vnd(*flight_range)} từ {origin_label}"
            if flight_range else None
        )

        reasons = [
            destination["reason"],
            f"Phù hợp với sở thích: {', '.join(profile.interests)}.",
        ]
        if flight_label:
            reasons.append(f"Vé máy bay ước tính: {flight_label}.")

        result.append(
            RecommendationItem(
                destination_id=dest_id,
                name=destination["name"],
                region=destination["region"],
                reasons=reasons,
                season_best=destination["best"],
                warning=warning,
                difficulty=destination["difficulty"],
                budget_band_vnd=f"{format_vnd_from_cny(*destination['budget_cny'], fx['rate'])}/ngày/người",
                estimated_transport_vnd=flight_label,
                pricing_source=fx["source"],
                pricing_checked_at=fx["checked_at"],
                source_ids=[source_id],
                confidence="likely",
            )
        )
    return result


def _source(title: str) -> UUID:
    for source in store.sources.values():
        if source.title == title:
            return source.source_id
    raise RuntimeError(f"Missing source: {title}")
