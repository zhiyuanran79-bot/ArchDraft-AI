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
    @staticmethod
    def _build_residential(floors, scale):
        return BuildingModel(
            building_type="residential", floors=floors, scale=scale, units="mm",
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
            plumbing_points=[], electrical_points=[],
        )

    @staticmethod
    def _build_commercial(floors, scale):
        return BuildingModel(
            building_type="commercial", floors=floors, scale=scale, units="mm",
            rooms=[
                Room(id="R1", name="open_office", area_m2=72, doors=2, windows=4),
                Room(id="R2", name="reception", area_m2=18, doors=1, windows=2),
                Room(id="R3", name="meeting_room", area_m2=24, doors=1, windows=1),
                Room(id="R4", name="kitchenette", area_m2=10, doors=1, windows=1),
            ],
            walls=[
                Wall(id="W1", type="external", thickness_mm=240, from_=[0, 0], to=[12000, 0]),
                Wall(id="W2", type="external", thickness_mm=240, from_=[12000, 0], to=[12000, 9000]),
                Wall(id="W3", type="external", thickness_mm=240, from_=[12000, 9000], to=[0, 9000]),
                Wall(id="W4", type="external", thickness_mm=240, from_=[0, 9000], to=[0, 0]),
                Wall(id="W5", type="internal", thickness_mm=120, from_=[0, 3000], to=[4000, 3000]),
                Wall(id="W6", type="internal", thickness_mm=120, from_=[8000, 3000], to=[12000, 3000]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=1500, offset_mm=2000),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, offset_mm=1500),
                Opening(id="D3", kind="door", wall_id="W6", width_mm=900, offset_mm=1500),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=2000, offset_mm=1000),
                Opening(id="WIN2", kind="window", wall_id="W2", width_mm=2000, offset_mm=5000),
                Opening(id="WIN3", kind="window", wall_id="W3", width_mm=2000, offset_mm=1000),
                Opening(id="WIN4", kind="window", wall_id="W3", width_mm=2000, offset_mm=5000),
            ],
            plumbing_points=[], electrical_points=[],
        )

    @staticmethod
    def _build_industrial(floors, scale):
        return BuildingModel(
            building_type="industrial", floors=floors, scale=scale, units="mm",
            rooms=[
                Room(id="R1", name="warehouse", area_m2=120, doors=2, windows=3),
                Room(id="R2", name="office", area_m2=20, doors=1, windows=1),
            ],
            walls=[
                Wall(id="W1", type="external", thickness_mm=300, from_=[0, 0], to=[15000, 0]),
                Wall(id="W2", type="external", thickness_mm=300, from_=[15000, 0], to=[15000, 10000]),
                Wall(id="W3", type="external", thickness_mm=300, from_=[15000, 10000], to=[0, 10000]),
                Wall(id="W4", type="external", thickness_mm=300, from_=[0, 10000], to=[0, 0]),
                Wall(id="W5", type="internal", thickness_mm=120, from_=[5000, 7000], to=[5000, 10000]),
                Wall(id="W6", type="internal", thickness_mm=120, from_=[0, 7000], to=[5000, 7000]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=3000, offset_mm=4000),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, offset_mm=500),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=1800, offset_mm=2000),
                Opening(id="WIN2", kind="window", wall_id="W3", width_mm=1800, offset_mm=3000),
            ],
            plumbing_points=[], electrical_points=[],
        )

    def analyze(self, image_path: str, params: Optional[dict] = None) -> BuildingModel:
        floors = params.get("floors", 1) if params else 1
        scale = params.get("scale", "1:100") if params else "1:100"
        building_type = params.get("building_type", "residential") if params else "residential"

        builders = {
            "residential": self._build_residential,
            "commercial": self._build_commercial,
            "industrial": self._build_industrial,
        }
        return builders.get(building_type, self._build_residential)(floors, scale)


class OpenAIVLMClient(VLMClient):
    def __init__(self, base_url=None, api_key=None, model=None):
        # Also try reading from .env file in project root
        env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
        if os.path.exists(env_file):
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, val = line.split("=", 1)
                        os.environ.setdefault(key.strip(), val.strip())

        self.base_url = base_url or os.environ.get("VLM_BASE_URL", "https://api.openai.com/v1")
        self.api_key = api_key or os.environ.get("VLM_API_KEY", "")
        self.model = model or os.environ.get("VLM_MODEL", "gpt-4o")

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


def _load_dotenv():
    """Load .env from project root (archdraft/) into os.environ."""
    env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    if key.strip() not in os.environ:
                        os.environ[key.strip()] = val.strip()


def get_vlm_client(mode=None, **kwargs) -> VLMClient:
    _load_dotenv()
    if mode is None:
        mode = os.environ.get("VLM_MODE", "mock")
    if mode == "mock":
        return MockVLMClient()
    elif mode == "real":
        return OpenAIVLMClient(**kwargs)
    else:
        raise ValueError(f"Unknown VLM mode: {mode}")
