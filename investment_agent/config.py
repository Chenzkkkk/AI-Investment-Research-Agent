from dataclasses import dataclass, field
import os
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
DEEPSEEK_MODEL_ID = "deepseek-flash"
DEEPSEEK_MODEL_LABEL = "DeepSeek-V4.1-Flash-1017"


OPENAI_MODELS = ("gpt-6.2-sol", "gpt-6.3-astra", "gpt-6.2-terra")


def local_config(root):
    """Read local credentials without exporting them into subprocess environments."""
    env = {k: v for k, v in dotenv_values(root / ".env", encoding="utf-8-sig").items() if v is not None}
    path = root / "API key.txt"
    if path.is_file():
        # Read only this named credential. Never treat the first sk-* line as OpenAI.
        key = dotenv_values(path, encoding="utf-8-sig", interpolate=False).get("OPENAI_API_KEY")
        if key and key.strip():
            env["OPENAI_API_KEY"] = key.strip()
    return {**env, **os.environ}


@dataclass
class Settings:
    root: Path = ROOT
    deepseek_key: str = field(default="", repr=False)
    mcp_key: str = field(default="", repr=False)
    skills_key: str = field(default="", repr=False)
    model: str = DEEPSEEK_MODEL_ID
    reasoning_effort: str = "high"
    deepseek_url: str = "https://api.deepseek.com"
    enable_miaoxiang: bool = True
    enable_choice: bool = False
    enable_ifind: bool = False
    enable_public: bool = True
    max_calls: int = 180
    max_rounds: int = 12
    max_output_tokens: int = 16384
    max_results: int = 5
    account_context_key: str = ""
    investment_style: str = "value"
    research_mode: str = "auto"
    research_pool_limit: int = 500
    research_top_n: int = 5
    enable_kronos: bool = False

    openai_key: str = field(default="", repr=False)
    deepseek_model: str = DEEPSEEK_MODEL_ID
    openai_use_system_proxy: bool = True
    budget: str = "standard"
    # Web tasks explicitly choose their model, including the intelligence workflow.
    task_model: str = ""

    @property
    def provider(self):
        return "openai" if self.model.startswith("gpt-") else "deepseek"

    @property
    def configured(self):
        return bool(self.openai_key if self.provider == "openai" else self.deepseek_key)

    @property
    def secrets(self):
        return (self.deepseek_key, self.openai_key, self.mcp_key, self.skills_key)

    def __post_init__(self):
        self.deepseek_url = self.deepseek_url.strip().rstrip("/")
        # The official endpoint serves the 1017 snapshot through this canonical model ID.
        if self.model.lower() in {
            "deepseek-v4.1-flash-1017",
            "deepseek-v4-flash",
            "deepseek-v4-flash-vision-exp",
        }:
            self.model = DEEPSEEK_MODEL_ID
        if self.provider == "deepseek":
            self.deepseek_model = self.model
        if self.reasoning_effort not in {"low", "high", "max"}:
            raise ValueError("DEEPSEEK_REASONING_EFFORT must be low, high or max")

    @classmethod
    def load(cls) -> "Settings":
        values = local_config(ROOT)
        get = values.get

        def flag(name, default):
            return get(name, str(default)).strip().lower() in {"true", "1", "yes"}

        ds = get("DEEPSEEK_MODEL", DEEPSEEK_MODEL_ID).strip()
        key = get("OPENAI_API_KEY", "").strip()
        default = "openai" if key and (ROOT / "API key.txt").is_file() else "deepseek"
        provider = get("RESEARCH_PROVIDER", default).strip().lower()
        if provider not in ("openai", "deepseek"):
            raise ValueError("RESEARCH_PROVIDER must be openai or deepseek")
        model = get("OPENAI_MODEL", OPENAI_MODELS[0]).strip() if provider == "openai" else ds
        if provider == "openai" and model not in OPENAI_MODELS:
            raise ValueError("Unsupported OPENAI_MODEL")
        return cls(
            deepseek_key=get("DEEPSEEK_API_KEY", "").strip(),
            mcp_key=get("MIAOXIANG_MCP_API_KEY", get("EM_API_KEY", "")).strip(),
            skills_key=get("MIAOXIANG_SKILLS_API_KEY", get("EM_API_KEY", "")).strip(),
            model=model,
            deepseek_model=ds,
            openai_key=key,
            openai_use_system_proxy=flag("OPENAI_USE_SYSTEM_PROXY", True),
            reasoning_effort=get("DEEPSEEK_REASONING_EFFORT", "high").strip().lower(),
            deepseek_url=get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            enable_miaoxiang=flag("ENABLE_MIAOXIANG", True),
            enable_choice=flag("ENABLE_CHOICE", False),
            enable_ifind=flag("ENABLE_IFIND", True),
            enable_public=flag("ENABLE_PUBLIC_DATA", True),
            enable_kronos=flag("ENABLE_KRONOS", False),
            max_calls=max(1, min(300, int(get("MAX_TOOL_CALLS_PER_REQUEST", "180")))),
            max_rounds=max(2, min(12, int(get("MAX_MODEL_ROUNDS", "12")))),
            max_output_tokens=max(256, min(65536, int(get("MAX_OUTPUT_TOKENS", "16384")))),
        )
