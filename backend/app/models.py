"""Schémas de validation des entrées de l'API (Pydantic)."""
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Requête HiveQL à analyser")
