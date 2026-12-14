"""Baseline (spec 06): a vision LLM grades the same synthetic photos, with the same table.

Shows with numbers what "just send the photo to an LLM" gives (ADR 001). Only synthetic photos
are sent. Needs OPENROUTER_API_KEY in the environment; LLM_MODEL picks the model.
Usage (from api/):  uv run python -m eval.baseline eval/synthetic/test/sample-00{0,1,2,3,4}.png
"""

import argparse
import base64
import json
import os
import time
from pathlib import Path

from openai import OpenAI

from eval.evaluate import NO_MANUAL_DEFECTS
from norm import MEASURED, NO_MARGIN, best_type, grade, is_better

DEFAULT_MODEL = "openai/gpt-5.4-mini"
OPENROUTER_URL = "https://openrouter.ai/api/v1"

PROMPT = """This is a top-down flatbed scan of parboiled polished rice (long grain) on a black
background, at {px_per_mm} pixels per millimeter. Look at every grain.
Size: "whole" if it is 4.50 mm long or more, "broken" if shorter, "quirera" if narrower than
1.60 mm. Defect: "rajado" (a red streak along the grain), "picado_manchado" (a black point, or a
dark yellow-brown stain at one end), or none.
Give each column as a percentage of the total grain AREA. Answer only with JSON:
{{"grains": <number of grains>, "broken_plus_quirera": <%>, "quirera": <%>, "rajado": <%>,
"picado_manchado": <%>}}"""


def parse_answer(text: str) -> dict[str, float]:
    """The four measured columns from the LLM's JSON answer. Raises ValueError if one is missing."""
    answer = json.loads(text)
    missing = [k for k in MEASURED if k not in answer]
    if missing:
        raise ValueError(f"the answer has no {missing}")
    return {k: float(answer[k]) for k in MEASURED}


def ask_llm(client: OpenAI, model: str, path: Path, px_per_mm: float) -> tuple[str, float | None]:
    """Send one photo; return the raw answer and its cost in US$ (if OpenRouter reports it)."""
    png = base64.b64encode(path.read_bytes()).decode()
    response = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT.format(px_per_mm=px_per_mm)},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{png}"}},
                ],
            }
        ],
        extra_body={"usage": {"include": True}},  # OpenRouter: put the cost in the usage
    )
    cost = getattr(response.usage, "cost", None)
    return response.choices[0].message.content or "", cost


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade synthetic photos with a vision LLM.")
    parser.add_argument("photos", type=Path, nargs="+", help="synthetic PNGs with their JSON")
    args = parser.parse_args()

    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    client = OpenAI(base_url=OPENROUTER_URL, api_key=os.environ["OPENROUTER_API_KEY"])
    right = dangerous = failed = 0
    costs: list[float] = []
    for path in args.photos:
        truth = json.loads(path.with_suffix(".json").read_text())
        true_pct = {k: truth["percent_by_weight"][k] for k in MEASURED}
        true_type = best_type({**NO_MANUAL_DEFECTS, **true_pct}, NO_MARGIN)

        start = time.perf_counter()
        text, cost = ask_llm(client, model, path, truth["px_per_mm"])
        seconds = time.perf_counter() - start
        if cost is not None:
            costs.append(cost)
        try:
            llm_pct = parse_answer(text)
        except ValueError as error:  # also catches bad JSON (json.JSONDecodeError)
            failed += 1
            print(f"{path.name}: no usable answer ({error})")
            continue

        llm_type = grade({**NO_MANUAL_DEFECTS, **llm_pct}).type
        right += llm_type == true_type
        dangerous += is_better(llm_type, true_type)
        print(
            f"{path.name}: LLM Type {llm_type}, rice Type {true_type}  "
            f"grains {json.loads(text).get('grains')} vs {len(truth['grains'])}  "
            f"{seconds:.1f} s  US$ {cost if cost is not None else '?'}"
        )
        print(f"    LLM {llm_pct}\n    truth {true_pct}")

    print(f"model: {model}  photos: {len(args.photos)}  right Type: {right}")
    print(f"dangerous (LLM better than the rice): {dangerous}  no usable answer: {failed}")
    if costs:
        print(f"cost per photo: US$ {sum(costs) / len(costs):.4f}")


if __name__ == "__main__":
    main()
