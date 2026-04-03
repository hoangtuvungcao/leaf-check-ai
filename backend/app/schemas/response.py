from typing import List, Optional

from pydantic import BaseModel, Field

class Treatment(BaseModel):
    instruction: str
    chemicals: Optional[List[str]] = None


class PredictionCandidate(BaseModel):
    label: str
    name: str
    confidence: float


class ImageQualityCheck(BaseModel):
    acceptable: bool
    issues: List[str] = Field(default_factory=list)
    width: int
    height: int
    brightness: float
    contrast: float
    edge_score: float
    severity_score: int = 0
    consistency_passed: Optional[bool] = None
    consistency_agreement: Optional[float] = None


class DiseaseResult(BaseModel):
    name: str
    confidence: float
    description: Optional[str] = None
    treatment: str
    image_url: Optional[str] = None
    report_id: Optional[int] = None
    yolo_time: Optional[float] = None
    total_time: Optional[float] = None
    top_predictions: List[PredictionCandidate] = Field(default_factory=list)
    quality_check: Optional[ImageQualityCheck] = None
    review_required: bool = False
    review_reason: Optional[str] = None
    decision: str = "accepted"

class PredictionResponse(BaseModel):
    success: bool
    data: Optional[DiseaseResult] = None
    error: Optional[str] = None
