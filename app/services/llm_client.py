"""Provider boundary. L1 ships a deterministic mock; real providers plug in here."""
from abc import ABC, abstractmethod
import os

class LLMClient(ABC):
    @abstractmethod
    def classify(self, message: str) -> dict: ...

class MockLLMClient(LLMClient):
    def classify(self, message: str) -> dict:
        return {"suggestion": "keyword_classifier", "language": "en"}

def get_llm_client() -> LLMClient:
    # Mock mode guarantees a zero-secret local run. Provider adapters are added in L2.
    return MockLLMClient()
