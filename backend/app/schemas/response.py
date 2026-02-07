from pydantic import BaseModel
from typing import List, Optional

class Treatment(BaseModel):
    instruction: str
    chemicals: Optional[List[str]] = None

class DiseaseResult(BaseModel):
    name: str
    confidence: float
    description: Optional[str] = None
    treatment: str
    image_url: Optional[str] = None
    report_id: Optional[int] = None
    yolo_time: Optional[float] = None
    total_time: Optional[float] = None

class PredictionResponse(BaseModel):
    success: bool
    data: Optional[DiseaseResult] = None
    error: Optional[str] = None
