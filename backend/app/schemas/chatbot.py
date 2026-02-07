from pydantic import BaseModel
from typing import List, Dict, Optional

class TinNhanChat(BaseModel):
    tin_nhan: str
    lich_su: Optional[List[Dict]] = None

class PhanTichAnhRequest(BaseModel):
    image_id: str
    cau_hoi: Optional[str] = None

class ChatResponse(BaseModel):
    success: bool
    message: str
    error: Optional[str] = None
