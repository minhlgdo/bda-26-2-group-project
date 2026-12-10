"""Send the analysis prompt plus one image to a vision LLM and time the call.

Uses Pydantic AI with any OpenAI-compatible Chat Completions endpoint. The reply
is requested in JSON mode and validated against `CohesiveResult`. The model can
call the `save_analysis_image` tool (analysis_tool.py) to save the overlay and
masks and get exact pixel counts.

To test without a server, swap the model: `with agent.override(model=TestModel()): ...`
"""

import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field

from pydantic_ai import (
    Agent,
    BinaryContent,
    ModelResponse,
    PromptedOutput,
    UnexpectedModelBehavior,
    capture_run_messages,
)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from analysis_tool import TOOL, AnalysisDeps
from schema import CohesiveResult


class ModelConfig(BaseModel):
    model_id: str = Field(min_length=1)  # model id, as the provider names it
    base_url: str | None = None  # None = OpenAI's endpoint
    api_key: str | None = None  # None = read OPENAI_API_KEY
    settings: dict[str, Any] = (
        {}
    )  # Pydantic AI ModelSettings, e.g. {"max_tokens": 8000}
    json_mode: bool = True  # send response_format={"type": "json_object"}
    retries: int = 0  # re-ask this many times if the JSON fails validation
    analysis_tool: bool = True  # offer save_analysis_image; False for servers without tool calling
    overlay_feedback: bool = True  # send the rendered overlay back to the model as an image


class RunResult(BaseModel):
    """One timed run of the prompt on one image."""

    image: str
    model: str
    started_at: str  # local ISO timestamp when the request was sent
    elapsed_s: float  # wall-clock seconds for the model call(s), retries included
    requests: int  # > 1 means validation retries happened
    input_tokens: int
    output_tokens: int
    result: CohesiveResult | None  # the validated JSON, or None if it failed
    error: str | None = None  # why it failed, if it did
    raw_text: str  # the model's last reply, as sent
    analysis_dir: str | None = None  # where save_analysis_image writes overlay.png and the masks
    analysis_calls: list[dict[str, Any]] = []  # each tool call's arguments and counts; the last is final


def load_prompt(path: str | Path) -> str:
    """Read the prompt and drop <!-- --> comments, so parts can be switched off."""
    text = re.sub(
        r"<!--.*?-->", "", Path(path).read_text(encoding="utf-8"), flags=re.DOTALL
    )
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def safe_name(text: str) -> str:
    """Make text safe as a single file or folder name."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text)


def run_dir(image: str | Path, model: str) -> Path:
    """Folder for one image and model, relative to the results folder: <stem>/<model>."""
    return Path(Path(image).stem) / safe_name(model)


def build_agent(config: ModelConfig) -> Agent[AnalysisDeps, CohesiveResult]:
    model = OpenAIChatModel(
        config.model_id,
        provider=OpenAIProvider(base_url=config.base_url, api_key=config.api_key),
        # Merged onto the provider's defaults; with PromptedOutput this sends
        # response_format={"type": "json_object"}.
        profile={"supports_json_object_output": config.json_mode},
        settings=config.settings,
    )
    # PromptedOutput: the schema goes in the request and the reply is plain JSON
    # text, rather than a tool call, which many local models can't make.
    return Agent(
        model,
        deps_type=AnalysisDeps,
        output_type=PromptedOutput(CohesiveResult),
        retries=config.retries,
        tools=[TOOL] if config.analysis_tool else [],
    )


def run_on_image(
    agent: Agent[AnalysisDeps, CohesiveResult],
    prompt: str,
    image_path: str | Path,
    out_dir: str | Path = "results",
    overlay_feedback: bool = True,
    clock: Callable[[], float] = time.perf_counter,
    now: Callable[[], datetime] = datetime.now,
) -> RunResult:
    """Send prompt + image to the model and time the call.

    Image loading happens before the clock starts. A reply that fails
    validation is recorded in `error`; connection and HTTP errors are raised.
    The file name is sent because the prompt treats "no pt" files differently.
    Tool output goes to out_dir/<image stem>/<model id>/.
    """
    image_path = Path(image_path)
    model_name = str(getattr(agent.model, "model_name", agent.model))
    deps = AnalysisDeps(
        image_path=image_path,
        out_root=Path(out_dir),
        run_dir=run_dir(image_path, model_name),
        return_overlay=overlay_feedback,
    )
    user_prompt = [
        prompt,
        f"Image file name: {image_path.name}",
        BinaryContent.from_path(image_path),
    ]
    started_at = now().isoformat(timespec="seconds")
    output, error = None, None

    with capture_run_messages() as messages:
        start = clock()
        try:
            output = agent.run_sync(user_prompt, deps=deps).output
        except UnexpectedModelBehavior as e:
            error = str(e)
        elapsed = clock() - start

    responses = [m for m in messages if isinstance(m, ModelResponse)]
    return RunResult(
        image=image_path.name,
        model=model_name,
        started_at=started_at,
        elapsed_s=elapsed,
        requests=len(responses),
        input_tokens=sum(r.usage.input_tokens for r in responses),
        output_tokens=sum(r.usage.output_tokens for r in responses),
        result=output,
        error=error,
        raw_text=(responses[-1].text or "") if responses else "",
        analysis_dir=str(deps.out_root / deps.run_dir) if deps.records else None,
        analysis_calls=deps.records,
    )


def save_result(result: RunResult, out_dir: str | Path) -> Path:
    """Write the run as JSON into out_dir/<stem>/<model>/, next to the analysis images."""
    stamp = result.started_at.replace(":", "").replace("-", "")
    path = Path(out_dir) / run_dir(result.image, result.model) / f"result_{stamp}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return path
