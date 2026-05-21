import os
import json
import base64
from abc import ABC, abstractmethod
from typing import Optional
from app.schemas.canonical import BuildingModel, Room, Wall, Opening
from app.vlm.prompt import SYSTEM_PROMPT


class VLMClient(ABC):
    @abstractmethod
    def analyze(self, image_path: str, params: Optional[dict] = None) -> BuildingModel:
        ...


class MockVLMClient(VLMClient):
    def analyze(self, image_path: str, params: Optional[dict] = None) -> BuildingModel:
        floors = params.get("floors", 1) if params else 1
        scale = params.get("scale", "1:100") if params else "1:100"
        building_type = params.get("building_type", "residential") if params else "residential"

        return BuildingModel(
            building_type=building_type,
            floors=floors,
            scale=scale,
            units="mm",
            rooms=[
                Room(id="R1", name="living_room", area_m2=28, doors=2, windows=2),
                Room(id="R2", name="bedroom", area_m2=16, doors=1, windows=1),
                Room(id="R3", name="kitchen", area_m2=12, doors=1, windows=1),
            ],
            walls=[
                Wall(id="W1", type="external", thickness_mm=240, from_=[0, 0], to=[8000, 0]),
                Wall(id="W2", type="external", thickness_mm=240, from_=[8000, 0], to=[8000, 6000]),
                Wall(id="W3", type="external", thickness_mm=240, from_=[8000, 6000], to=[0, 6000]),
                Wall(id="W4", type="external", thickness_mm=240, from_=[0, 6000], to=[0, 0]),
                Wall(id="W5", type="internal", thickness_mm=120, from_=[4000, 0], to=[4000, 6000]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=900, offset_mm=500),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, offset_mm=1500),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=1500, offset_mm=1000),
                Opening(id="WIN2", kind="window", wall_id="W3", width_mm=1200, offset_mm=2000),
            ],
            plumbing_points=[],
            electrical_points=[],
        )


class OpenAIVLMClient(VLMClient):
    def __init__(self, base_url=None, api_key=None, model=None):
        self.base_url = base_url or os.environ.get(
            "VLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
        self.api_key = api_key or os.environ.get("VLM_API_KEY", "")
        self.model = model or os.environ.get("VLM_MODEL", "qwen-vl-max")

    def analyze(self, image_path: str, params: Optional[dict] = None) -> BuildingModel:
        import httpx

        if not self.api_key:
            raise ValueError("VLM_API_KEY not set. Set the environment variable or pass api_key.")

        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        ext = os.path.splitext(image_path)[1].lower()
        mime_map = {
            ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".png": "image/png", ".webp": "image/webp",
        }
        mime_type = mime_map.get(ext, "image/png")

        user_text = "Analyze this architectural floor plan and output the building elements as JSON."
        if params:
            user_text += f"\nAdditional parameters: {json.dumps(params)}"

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_data}"}},
                ],
            },
        ]

        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 4096,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()
        raw = data["choices"][0]["message"]["content"].strip()

        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        return BuildingModel.model_validate_json(raw)


def get_vlm_client(mode="mock", **kwargs) -> VLMClient:
    if mode == "mock":
        return MockVLMClient()
    elif mode == "real":
        return OpenAIVLMClient(**kwargs)
    else:
        raise ValueError(f"Unknown VLM mode: {mode}")
