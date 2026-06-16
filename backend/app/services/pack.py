from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from app.core.schemas import ReadinessPack, TripProfile
from app.core.text import clean_text
from app.services.ai_agents import run_supervisor_workers
from app.services.live_data import format_vnd_from_cny, get_cny_vnd_rate, get_weather_forecast
from app.services.recommendations import DESTINATIONS, INTL_FLIGHT_VND
from app.services.store import store


def build_pack(profile: TripProfile, selected_destination_ids: list[str]) -> ReadinessPack:
    selected = [item for item in DESTINATIONS if item["id"] in selected_destination_ids]
    destination_names = [item["name"] for item in selected] or selected_destination_ids
    origin_city = getattr(profile, "origin_city", "hanoi")
    origin_label = _origin_label(origin_city)
    fx = get_cny_vnd_rate()
    planning_numbers = _planning_numbers(profile, selected, origin_city, fx["rate"])
    source_ids = {
        _source("CVASC Ho Chi Minh City - visa procedure"),
        _source("CVASC Ho Chi Minh City - contact and office hours"),
        _source("Ant Group - Alipay+ in China and international bank cards"),
        _source("Tencent - Weixin Pay for overseas users visiting China"),
        _source("Open-Meteo"),
        _source("ExchangeRate-API open CNY rates"),
        _source("Curated China destination knowledge base"),
        _source("Curated booking readiness checklist"),
        _source("Curated travel tools checklist"),
    }
    sources = [store.sources[source_id] for source_id in source_ids]

    visa_office = _visa_office(origin_city)
    visa_content = [
        f"Nơi khởi hành: {origin_label} → Nộp hồ sơ tại: {visa_office['name']}.",
        f"Địa chỉ: {visa_office['address']}.",
        f"Mục đích khai báo: {_purpose_label(profile.travel_purpose)}.",
        f"Loại visa có khả năng phù hợp: {_visa_type(profile.travel_purpose)}.",
        "Chuẩn bị hộ chiếu, ảnh, lịch trình, đặt phòng/vé máy bay tham khảo và form theo yêu cầu trung tâm.",
        "Nên nộp trước 15-20 ngày làm việc và theo dõi thông báo mới từ CVASC/lãnh sự.",
    ]
    if profile.marriage_cert_history:
        visa_content.append(
            "Cảnh báo: nếu từng xin chứng nhận lãnh sự cho giấy xác nhận hôn nhân với công dân Trung Quốc, hãy xác minh trực tiếp với CVASC/lãnh sự trước khi nộp visa du lịch."
        )
    else:
        visa_content.append(
            "Nếu từng xin chứng nhận lãnh sự cho giấy xác nhận hôn nhân với công dân Trung Quốc, cần xác minh lại trước khi nộp visa du lịch."
        )

    sections = {
        "overview": {
            "title": "Tổng quan chuyến đi",
            "origin": origin_label,
            "destinations": destination_names,
            "duration_days": profile.duration_days,
            "party_size": profile.party_size,
            "travel_purpose": _purpose_label(profile.travel_purpose),
            "experience_level": "Lần đầu" if profile.experience_level == "first_time" else "Đã từng đi",
            "planning_numbers": planning_numbers,
            "notes": [
                "Đây là bản Trip Readiness Pack tham khảo cho giai đoạn trước chuyến đi.",
                "Nên kiểm tra lại thông tin visa, thanh toán và lịch lễ hội trước khi đặt dịch vụ.",
            ],
        },
        "weather": {
            "title": "Thời tiết thường gặp và trang phục",
            "month": profile.month,
            "summary": _weather_summary(profile.month),
            "live_forecast": _live_weather(selected),
            "seasonal_range": _seasonal_weather_range(profile.month),
            "packing": _packing(profile.month, selected_destination_ids),
            "source_id": _source("Open-Meteo"),
        },
        "visa": {
            "title": "Visa checklist",
            "content": visa_content,
            "source": _risk_source("CVASC Ho Chi Minh City - visa procedure"),
            "sources": [
                _risk_source("CVASC Ho Chi Minh City - visa procedure"),
                _risk_source("CVASC Ho Chi Minh City - contact and office hours"),
            ],
            "disclaimer": "Thông tin tham khảo, cập nhật theo nguồn đã liệt kê. Xác minh với đại sứ quán/CVASC trước khi nộp hồ sơ. Chatbot không chịu trách nhiệm pháp lý.",
            "key_metrics": {
                "recommended_submit_before_days": "15-20 ngày làm việc",
                "document_photo_count": "2 ảnh",
                "passport_validity_buffer_months": "Tối thiểu 6 tháng",
                "manual_check_required": "Có" if profile.marriage_cert_history else "Không bắt buộc",
            },
            "needs_human_review": profile.marriage_cert_history,
        },
        "payment": {
            "title": "Alipay / WeChat Pay",
            "content": [
                "Cài Alipay và WeChat Pay từ Việt Nam, đăng ký bằng số điện thoại có thể nhận SMS.",
                "Liên kết thẻ Visa/Mastercard quốc tế; ưu tiên Alipay, WeChat Pay làm backup.",
                "Test giao dịch nhỏ trước chuyến đi nếu có thể.",
                "Tắt VPN trước khi thanh toán để tránh sai khớp IP/GPS.",
                "Tài khoản foreigner có thể bị giới hạn tính năng chuyển tiền, nên xem đây là công cụ mua hàng/dịch vụ.",
            ],
            "key_metrics": {
                "cash_reserve_cny": "500-1.000 CNY/nhóm",
                "cash_reserve_vnd": format_vnd_from_cny(500, 1000, fx["rate"]),
                "wallet_count": "2 ví: Alipay + WeChat Pay",
                "backup_card_count": "2 thẻ quốc tế",
                "rate_used_cny_vnd": f"1 CNY ≈ {fx['rate']:,} VND".replace(",", "."),
            },
            "source": _risk_source("Ant Group - Alipay+ in China and international bank cards"),
            "sources": [
                _risk_source("Ant Group - Alipay+ in China and international bank cards"),
                _risk_source("Tencent - Weixin Pay for overseas users visiting China"),
            ],
            "disclaimer": "Thông tin thanh toán có thể thay đổi theo app, ngân hàng và merchant. Hãy xác minh trong app chính thức trước khi sử dụng.",
            "needs_human_review": True,
        },
        "booking": _booking_section(profile, selected, destination_names, origin_label),
        "internet": {
            "title": "Internet và app cần cài",
            "content": [
                "Cài VPN từ Việt Nam và test trước khi đi; tắt VPN khi dùng Alipay/WeChat Pay.",
                "Cần app: Alipay, WeChat, Didi, 12306, Amap/Gaode Maps, Baidu Translate, Meituan.",
                "Google Maps, Gmail, YouTube, Facebook, Instagram và một số dịch vụ Google cần VPN tại Trung Quốc.",
                "SIM/eSIM nên chuẩn bị trước nếu cần đến nơi là có mạng ngay.",
            ],
            "verification_status": "Cần xác minh thủ công trước khi phát hành cho người dùng thật; không có nguồn chính thức ổn định được gắn cho checklist này trong MVP.",
            "key_metrics": {
                "recommended_esim_data": "5-10 GB cho 5-7 ngày",
                "daily_data_buffer": "1-2 GB/ngày/người",
                "must_install_before_departure": "6 app",
                "offline_download_time": "30-45 phút trước chuyến đi",
            },
            "disclaimer": "Checklist internet/app là nội dung vận hành cần xác minh thủ công trước khi dùng, vì khả dụng của VPN, SIM và app có thể thay đổi theo thời điểm, nhà mạng và phiên bản app.",
            "needs_human_review": True,
        },
        "travel_tools": _travel_tools_section(destination_names),
        "sources_to_verify": {
            "title": "Nguồn cần xác minh",
            "items": [source.model_dump(mode="json") for source in sources if source.risk_level in {"high", "medium"}],
        },
    }

    ai_result = run_supervisor_workers(
        profile=profile,
        destination_names=destination_names,
        sections=sections,
        source_allowlist=[source.model_dump(mode="json") for source in sources],
    )
    sections = ai_result["sections"]
    if ai_result.get("enabled"):
        sections["agent_trace"] = {
            "title": "AI agent tool trace",
            "enabled": True,
            "model": ai_result.get("model"),
            "total_cost_vnd": ai_result.get("total_cost_vnd", 0),
            "supervisor": ai_result.get("supervisor"),
            "workers": ai_result.get("results", []),
            "note": "Agent phải gọi tool, quan sát dữ liệu backend/source allowlist, rồi mới được kết luận. Không được tự tạo URL nguồn.",
        }
    else:
        sections["agent_trace"] = {
            "title": "AI agent tool trace",
            "enabled": False,
            "workers": [],
            "tool_steps": 0,
            "note": "Agent chưa chạy vì ABOARD_AI_ENABLED=0 hoặc thiếu OPENROUTER_API_KEY.",
        }

    sections = clean_text(sections)
    sources = clean_text(sources)

    pack = ReadinessPack(
        pack_id=uuid4(),
        profile_id=profile.profile_id,
        sections=sections,
        sources=sources,
        export_status="ready",
        generated_at=datetime.now(timezone.utc),
    )
    store.save_pack(pack)
    return pack


def render_text(pack: ReadinessPack) -> str:
    lines = ["TRIP READINESS PACK", ""]
    for section in pack.sections.values():
        lines.append(section.get("title", "Section"))
        for key, value in section.items():
            if key == "title":
                continue
            if isinstance(value, list):
                lines.extend(f"- {item}" for item in value)
            elif isinstance(value, dict):
                lines.append(f"- {key}: {value.get('title') or value.get('url') or value}")
            else:
                lines.append(f"- {key}: {value}")
        lines.append("")
    return "\n".join(lines)


def render_pdf_bytes(pack: ReadinessPack) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    font_name = _register_unicode_font()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Trip Readiness Pack",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("AboardTitle", parent=styles["Title"], fontName=font_name, fontSize=18, leading=22)
    heading_style = ParagraphStyle("AboardHeading", parent=styles["Heading2"], fontName=font_name, fontSize=13, leading=16)
    body_style = ParagraphStyle("AboardBody", parent=styles["BodyText"], fontName=font_name, fontSize=9.5, leading=13)

    story = [Paragraph("Trip Readiness Pack", title_style), Spacer(1, 8)]
    for section in pack.sections.values():
        story.append(Paragraph(_escape_pdf_text(str(section.get("title", "Section"))), heading_style))
        for key, value in section.items():
            if key == "title":
                continue
            story.append(Paragraph(f"<b>{_escape_pdf_text(str(key))}</b>: {_escape_pdf_text(_compact_value(value))}", body_style))
        story.append(Spacer(1, 6))

    document.build(story)
    return buffer.getvalue()


def _register_unicode_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    ]
    for path in candidates:
        if path.exists():
            font_name = f"Aboard-{path.stem}"
            if font_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(font_name, str(path)))
            return font_name
    return "Helvetica"


def _compact_value(value) -> str:
    if isinstance(value, list):
        return "; ".join(_compact_value(item) for item in value[:12])
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if key in {"_usage", "usage"}:
                continue
            parts.append(f"{key}: {_compact_value(item)}")
        return "; ".join(parts)
    return str(value)


def _escape_pdf_text(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _weather_summary(month: int) -> str:
    if month in {12, 1, 2}:
        return "Mùa đông: miền Bắc lạnh, cần áo ấm nhiều lớp; miền Nam dễ chịu hơn."
    if month in {3, 4, 5}:
        return "Mùa xuân: thời tiết dễ chịu, có mưa nhẹ và các điểm hoa/lễ hội đông."
    if month in {6, 7, 8}:
        return "Mùa hè: nóng ẩm, mưa nhiều ở nhiều vùng; cần áo mưa nhẹ và kế hoạch linh hoạt."
    return "Mùa thu: nhìn chung dễ đi, nhiệt độ vừa phải và hợp với lịch trình ngoài trời."


def _planning_numbers(profile: TripProfile, selected: list[dict], origin_city: str, rate: int) -> dict:
    destination = selected[0] if selected else {}
    budget_cny = destination.get("budget_cny") or (500, 800)
    transport_cny = destination.get("transport_cny") or (250, 650)
    flight_range = INTL_FLIGHT_VND.get(origin_city, INTL_FLIGHT_VND["hanoi"]).get(destination.get("id", ""), (3_500_000, 7_000_000))
    daily_low_vnd = int(budget_cny[0] * rate)
    daily_high_vnd = int(budget_cny[1] * rate)
    trip_low_vnd = daily_low_vnd * profile.duration_days
    trip_high_vnd = daily_high_vnd * profile.duration_days
    group_low_vnd = trip_low_vnd * profile.party_size
    group_high_vnd = trip_high_vnd * profile.party_size
    return {
        "rate_used_cny_vnd": rate,
        "daily_budget_cny": f"{budget_cny[0]}-{budget_cny[1]} CNY/người",
        "daily_budget_vnd": _vnd_range(daily_low_vnd, daily_high_vnd),
        "trip_budget_per_person_vnd": _vnd_range(trip_low_vnd, trip_high_vnd),
        "trip_budget_group_vnd": _vnd_range(group_low_vnd, group_high_vnd),
        "international_flight_vnd": _vnd_range(flight_range[0], flight_range[1]),
        "local_transport_cny": f"{transport_cny[0]}-{transport_cny[1]} CNY/người",
        "cash_reserve_cny": "500-1.000 CNY/nhóm",
        "visa_submit_before_days": "15-20 ngày làm việc",
    }


def _seasonal_weather_range(month: int) -> dict:
    if month in {12, 1, 2}:
        return {"temperature_min_c": -3, "temperature_max_c": 12, "rain_probability_pct": 20, "label": "Lạnh, khô hơn ở miền Bắc"}
    if month in {3, 4, 5}:
        return {"temperature_min_c": 10, "temperature_max_c": 24, "rain_probability_pct": 35, "label": "Mát, có mưa nhẹ"}
    if month in {6, 7, 8}:
        return {"temperature_min_c": 24, "temperature_max_c": 34, "rain_probability_pct": 55, "label": "Nóng ẩm, mưa nhiều hơn"}
    return {"temperature_min_c": 14, "temperature_max_c": 27, "rain_probability_pct": 30, "label": "Dễ đi, trời mát"}


def _vnd_range(low: int, high: int) -> str:
    return f"{_format_vnd(low)}-{_format_vnd(high)} VND"


def _format_vnd(value: int) -> str:
    rounded = int(round(value / 10000) * 10000)
    return f"{rounded:,}".replace(",", ".")


def _packing(month: int, destination_ids: list[str]) -> list[str]:
    items = ["Giày đi bộ êm chân", "Sạc dự phòng", "Hộ chiếu bản photo", "Thuốc cá nhân có nhãn rõ"]
    if month in {12, 1, 2}:
        items.extend(["Áo khoác ấm", "Layering 3 lớp", "Khăn cổ và mũ"])
    if month in {6, 7, 8, 9}:
        items.extend(["Áo mưa nhẹ", "Kem chống nắng SPF50+", "Quần áo nhanh khô"])
    if "zhangjiajie" in destination_ids:
        items.extend(["Giày chống trượt", "Áo mưa mỏng khi trekking"])
    if "hainan" in destination_ids:
        items.extend(["Đồ biển", "Kính râm", "Kem chống nắng SPF50+"])
    return items


def _live_weather(selected: list[dict]) -> dict:
    if not selected:
        return {"note": "Không có điểm đến để gọi API thời tiết."}
    destination = selected[0]
    forecast = get_weather_forecast(destination["lat"], destination["lon"])
    if forecast.get("source") == "fallback":
        return {
            "destination": destination["name"],
            "note": "Không lấy được forecast live, đang dùng mô tả theo mùa.",
            "checked_at": forecast.get("checked_at"),
        }
    return {
        "destination": destination["name"],
        "temperature_min_c": forecast["temperature_min_c"],
        "temperature_max_c": forecast["temperature_max_c"],
        "rain_probability_pct": forecast.get("rain_probability_pct"),
        "source": forecast["source"],
        "checked_at": forecast["checked_at"],
    }


def _booking_section(profile: TripProfile, selected: list[dict], destination_names: list[str], origin_label: str) -> dict:
    primary_destination = selected[0]["name"] if selected else (destination_names[0] if destination_names else "Trung Quốc")
    search_query = "+".join([origin_label, primary_destination, str(profile.month), "flight hotel tour"])
    return {
        "title": "Vé máy bay, khách sạn và tour",
        "content": [
            "So sánh ít nhất 2-3 nguồn trước khi thanh toán vé máy bay, khách sạn hoặc tour.",
            "Kiểm tra kỹ điều kiện hoàn/hủy, hành lý, giờ bay, sân bay đến, thuế phí và chính sách đổi tên.",
            "Ưu tiên khách sạn gần metro hoặc điểm đón tour; lưu địa chỉ tiếng Trung để dùng với taxi hoặc bản đồ.",
            "Với tour, xác nhận ngôn ngữ hướng dẫn, điểm đón/trả, bữa ăn, vé vào cửa và phụ phí bắt buộc.",
            "Không nhập hộ chiếu, CCCD hoặc thẻ ngân hàng vào chatbot; chỉ nhập trên trang/app chính thức của nhà cung cấp.",
        ],
        "flight_checklist": [
            f"Tuyến gợi ý: {origin_label} -> {primary_destination}.",
            "Chụp lại mã đặt chỗ, điều kiện vé, hạn thanh toán và email xác nhận.",
            "Nếu bay nối chuyến, kiểm tra thời gian nối chuyến và yêu cầu transit/visa liên quan.",
        ],
        "hotel_checklist": [
            "Kiểm tra tên khách sạn bằng tiếng Trung, địa chỉ, số điện thoại và khoảng cách đến metro.",
            "Xác nhận khách sạn nhận khách nước ngoài và có chính sách check-in bằng hộ chiếu.",
            "Ưu tiên đặt có hoàn hủy linh hoạt nếu lịch visa/chuyến bay chưa chắc chắn.",
        ],
        "tour_checklist": [
            "Đọc đánh giá gần đây, đặc biệt về lịch trình bị rút ngắn, điểm mua sắm bắt buộc hoặc phụ phí.",
            "Xác nhận tour có phù hợp người đi lần đầu, người lớn tuổi hoặc trẻ em trong nhóm.",
            "Lưu hotline nhà điều hành tour và điểm hẹn offline trước ngày khởi hành.",
        ],
        "integration_targets": [
            {"type": "flight", "label": "Flight search adapter", "status": "ready_for_provider_api"},
            {"type": "hotel", "label": "Hotel search adapter", "status": "ready_for_provider_api"},
            {"type": "tour", "label": "Tour marketplace adapter", "status": "ready_for_provider_api"},
        ],
        "search_url": f"https://www.google.com/search?q={search_query}",
        "source": _risk_source("Curated booking readiness checklist"),
        "disclaimer": "Aboard chỉ hỗ trợ chuẩn bị và so sánh thông tin. Người dùng tự kiểm tra, tự đặt và tự thanh toán trên kênh chính thức của nhà cung cấp.",
        "needs_human_review": True,
    }


def _travel_tools_section(destination_names: list[str]) -> dict:
    destination_label = ", ".join(destination_names) if destination_names else "điểm đến"
    return {
        "title": "Dịch thuật, thanh toán và bản đồ offline",
        "translation": [
            "Tải sẵn gói tiếng Trung giản thể trong app dịch trước khi đi.",
            "Lưu các câu cần dùng: địa chỉ khách sạn, dị ứng thực phẩm, nhờ gọi taxi, hỏi hóa đơn và hỏi đường.",
            "Chuẩn bị ảnh chụp tên địa điểm bằng tiếng Trung để đưa cho tài xế hoặc nhân viên khách sạn.",
        ],
        "payment": [
            "Chuẩn bị Alipay và WeChat Pay trước chuyến đi, liên kết thẻ quốc tế và thử giao dịch nhỏ nếu có thể.",
            "Mang thêm tiền mặt CNY dự phòng cho taxi, điểm nhỏ hoặc khi ví điện tử không hoạt động.",
            "Không lưu số thẻ hoặc ảnh giấy tờ trong chatbot; chỉ nhập trên app thanh toán chính thức.",
        ],
        "offline_maps": [
            f"Tải offline map/khu vực yêu thích cho {destination_label} trước khi rời Việt Nam.",
            "Lưu khách sạn, sân bay/ga tàu, điểm tham quan và điểm hẹn tour vào danh sách yêu thích.",
            "Lưu ảnh QR/địa chỉ tiếng Trung vì một số app bản đồ quốc tế có thể thiếu dữ liệu tại Trung Quốc.",
        ],
        "recommended_apps": [
            "Baidu Translate hoặc app dịch có offline pack tiếng Trung.",
            "Alipay, WeChat/Weixin Pay.",
            "Amap/Gaode Maps hoặc Baidu Maps; thêm Apple Maps nếu dùng iOS.",
            "Didi, 12306, Trip.com hoặc app đặt dịch vụ đã quen dùng.",
        ],
        "source": _risk_source("Curated travel tools checklist"),
        "disclaimer": "Khả dụng của app, thanh toán và bản đồ có thể thay đổi theo thiết bị, phiên bản app, ngân hàng, nhà mạng và khu vực. Cần kiểm tra lại trước ngày đi.",
        "needs_human_review": True,
    }


def _origin_label(origin_city: str) -> str:
    return {
        "hanoi": "Hà Nội",
        "hcm": "TP. Hồ Chí Minh",
        "danang": "Đà Nẵng",
    }.get(origin_city, "Hà Nội")


def _visa_office(origin_city: str) -> dict:
    """Trả về thông tin văn phòng nộp visa gần nhất theo thành phố khởi hành."""
    offices = {
        "hanoi": {
            "name": "Đại sứ quán Trung Quốc tại Hà Nội",
            "address": "46 Hoàng Diệu, Ba Đình, Hà Nội",
        },
        "hcm": {
            "name": "Tổng lãnh sự quán Trung Quốc tại TP.HCM (CVASC)",
            "address": "39 Nguyễn Thị Minh Khai, Quận 1, TP. Hồ Chí Minh",
        },
        "danang": {
            "name": "Đại sứ quán Trung Quốc tại Hà Nội (gần nhất với Đà Nẵng)",
            "address": "46 Hoàng Diệu, Ba Đình, Hà Nội — hoặc ủy thác qua dịch vụ visa tại Đà Nẵng",
        },
    }
    return offices.get(origin_city, offices["hanoi"])


def _purpose_label(purpose: str) -> str:
    return {
        "tourism": "Du lịch",
        "family_visit": "Thăm thân",
        "business": "Công việc / hội nghị",
    }.get(purpose, "Du lịch")


def _visa_type(purpose: str) -> str:
    return {
        "tourism": "L",
        "family_visit": "Q/S tùy quan hệ và thời gian lưu trú",
        "business": "M/F tùy thư mời và mục đích làm việc",
    }.get(purpose, "L")


def _source(title: str) -> UUID:
    for source in store.sources.values():
        if source.title == title:
            return source.source_id
    raise RuntimeError(f"Missing source: {title}")


def _risk_source(title: str) -> dict:
    source = store.sources[_source(title)]
    return {
        "title": source.title,
        "url": source.url,
        "last_checked_at": source.last_checked_at.date().isoformat(),
        "confidence": source.confidence,
    }
