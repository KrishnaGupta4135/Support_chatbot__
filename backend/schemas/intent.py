from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class IntentBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = None
    training_examples: List[str] = []
    response_template: Optional[str] = None


class IntentCreate(IntentBase):
    pass


class IntentUpdate(BaseModel):
    description: Optional[str] = None
    training_examples: Optional[List[str]] = None
    response_template: Optional[str] = None


class IntentOut(IntentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
