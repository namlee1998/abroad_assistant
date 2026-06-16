from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


Interest = Literal["nature", "food", "city", "culture"]
ExperienceLevel = Literal["first_time", "returning"]
Confidence = Literal["confirmed", "likely", "unverified"]
TravelPurpose = Literal["tourism", "family_visit", "business"]
OriginCity = Literal["hanoi", "hcm", "danang"]


class TripProfileCreate(BaseModel):
    month: int = Field(ge=1, le=12)
    duration_days: int = Field(ge=1, le=30)
    party_size: int = Field(ge=1, le=20)
    interests: list[Interest] = Field(min_length=1, max_length=4)
    experience_level: ExperienceLevel
    travel_purpose: TravelPurpose = "tourism"
    marriage_cert_history: bool = False
    origin_city: OriginCity = "hanoi"


class TripProfile(TripProfileCreate):
    profile_id: UUID
    session_id: UUID
    selected_destinations: list[str] = []
    created_at: datetime
    updated_at: datetime


class SourceRecord(BaseModel):
    source_id: UUID
    title: str
    url: str
    source_type: Literal["official", "service", "community", "curated"]
    last_checked_at: datetime
    risk_level: Literal["high", "medium", "low"]
    confidence: Confidence = "confirmed"


class RecommendationItem(BaseModel):
    destination_id: str
    name: str
    region: str
    reasons: list[str]
    season_best: str
    warning: str | None = None
    difficulty: Literal["easy", "medium", "hard"]
    budget_band_vnd: str
    estimated_transport_vnd: str | None = None
    pricing_source: str | None = None
    pricing_checked_at: str | None = None
    source_ids: list[UUID]
    confidence: Confidence


class RecommendationResponse(BaseModel):
    recommendations: list[RecommendationItem]


class PackGenerateRequest(BaseModel):
    profile_id: UUID
    selected_destination_ids: list[str] = Field(min_length=1, max_length=5)


class PackGenerateResponse(BaseModel):
    pack_id: UUID
    status: Literal["generating", "ready"]


class ReadinessPack(BaseModel):
    pack_id: UUID
    profile_id: UUID
    sections: dict
    sources: list[SourceRecord]
    export_status: Literal["draft", "ready", "exported"]
    share_token: str | None = None
    share_token_expiry: datetime | None = None
    generated_at: datetime


class ExportRequest(BaseModel):
    format: Literal["pdf", "text"]


class FeedbackRequest(BaseModel):
    answer_id: str = Field(min_length=1, max_length=80)
    rating: Literal["helpful", "unhelpful", "wrong_source"]
    issue_type: Literal["outdated", "inaccurate", "missing", "other"]
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    feedback_id: UUID


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    cost_per_pack_today_vnd: int


class ReviewUpdateRequest(BaseModel):
    status: Literal["approved", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=1000)
