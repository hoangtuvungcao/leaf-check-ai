from __future__ import annotations

import argparse
import io
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from _runtime import ensure_backend_path


BACKEND_DIR = ensure_backend_path()

from app.services.ai_service import bo_phan_loai
from app.utils.data_utils import canonicalize_class_label


@dataclass(slots=True)
class PredictCase:
    name: str
    image_path: Path
    expected_label: str
    min_confidence: float = 0.5


@dataclass(slots=True)
class GeneratedCase:
    name: str
    image_bytes: bytes
    expectation: str
    source_label: str | None = None


def _as_bytes(image: Image.Image, *, fmt: str = "JPEG", quality: int = 92) -> bytes:
    buffer = io.BytesIO()
    save_kwargs = {"format": fmt}
    if fmt.upper() == "JPEG":
        save_kwargs["quality"] = quality
    image.save(buffer, **save_kwargs)
    return buffer.getvalue()


def collect_fixed_cases(*, cases_per_class: int = 2, max_cases: int = 50) -> list[PredictCase]:
    root = BACKEND_DIR / "training_data" / "prepared" / "test"
    cases: list[PredictCase] = []
    for class_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        selected_files = sorted(path for path in class_dir.iterdir() if path.is_file())[:cases_per_class]
        for image_path in selected_files:
            cases.append(
                PredictCase(
                    name=f"{class_dir.name}:{image_path.name}",
                    image_path=image_path,
                    expected_label=class_dir.name,
                )
            )
            if len(cases) >= max_cases:
                return cases
    return cases


def _pick_quality_seed_cases(limit: int = 5) -> list[PredictCase]:
    fixed_cases = collect_fixed_cases(cases_per_class=1, max_cases=limit)
    return fixed_cases


def generate_quality_cases() -> list[GeneratedCase]:
    generated: list[GeneratedCase] = []
    for seed_case in _pick_quality_seed_cases():
        image = Image.open(seed_case.image_path).convert("RGB")
        dark = ImageEnhance.Brightness(image).enhance(0.18)
        blur = image.filter(ImageFilter.GaussianBlur(radius=7))
        bright = ImageEnhance.Brightness(image).enhance(2.8)
        tiny = image.resize((96, 96))
        variants = {
            "dark": _as_bytes(dark),
            "blur": _as_bytes(blur),
            "bright": _as_bytes(bright),
            "tiny": _as_bytes(tiny),
        }
        for variant_name, image_bytes in variants.items():
            generated.append(
                GeneratedCase(
                    name=f"{variant_name}:{seed_case.expected_label}",
                    image_bytes=image_bytes,
                    expectation="quality_fail",
                    source_label=seed_case.expected_label,
                )
            )
    return generated


def generate_ood_cases() -> list[GeneratedCase]:
    cases: list[GeneratedCase] = []
    solid_colors = {
        "solid_black": (0, 0, 0),
        "solid_white": (255, 255, 255),
        "solid_gray": (128, 128, 128),
        "solid_green": (30, 140, 30),
    }
    for name, color in solid_colors.items():
        cases.append(
            GeneratedCase(
                name=name,
                image_bytes=_as_bytes(Image.new("RGB", (512, 512), color), fmt="PNG"),
                expectation="ood_abstain",
            )
        )

    checker = Image.new("RGB", (512, 512), "white")
    draw = ImageDraw.Draw(checker)
    for y in range(0, 512, 32):
        for x in range(0, 512, 32):
            if (x // 32 + y // 32) % 2 == 0:
                draw.rectangle([x, y, x + 31, y + 31], fill="black")
    cases.append(
        GeneratedCase(
            name="checkerboard",
            image_bytes=_as_bytes(checker, fmt="PNG"),
            expectation="ood_abstain",
        )
    )

    gradient = Image.new("RGB", (512, 512))
    pixels = gradient.load()
    for y in range(512):
        for x in range(512):
            pixels[x, y] = (x // 2, y // 2, (x + y) // 4)
    cases.append(
        GeneratedCase(
            name="gradient",
            image_bytes=_as_bytes(gradient, fmt="PNG"),
            expectation="ood_abstain",
        )
    )

    random.seed(42)
    noise = Image.new("RGB", (256, 256))
    pixels = noise.load()
    for y in range(256):
        for x in range(256):
            pixels[x, y] = (
                random.randrange(256),
                random.randrange(256),
                random.randrange(256),
            )
    cases.append(
        GeneratedCase(
            name="noise",
            image_bytes=_as_bytes(noise, fmt="PNG"),
            expectation="ood_abstain",
        )
    )
    return cases


def _predict_label(result) -> str:
    return canonicalize_class_label(
        result.top_predictions[0].label if result.top_predictions else result.name
    )


def evaluate_fixed_cases(cases: list[PredictCase]) -> tuple[list[dict], list[dict]]:
    results: list[dict] = []
    failures: list[dict] = []
    for case in cases:
        result = bo_phan_loai.du_doan(case.image_path.read_bytes())
        predicted_label = _predict_label(result)
        passed = (
            predicted_label == case.expected_label
            and result.confidence >= case.min_confidence
            and not result.review_required
            and result.decision == "accepted"
        )
        payload = {
            "suite": "fixed",
            "name": case.name,
            "image_path": str(case.image_path),
            "expected_label": case.expected_label,
            "predicted_label": predicted_label,
            "confidence": result.confidence,
            "review_required": result.review_required,
            "review_reason": result.review_reason,
            "decision": result.decision,
            "top_predictions": [candidate.model_dump() for candidate in result.top_predictions],
            "quality_check": result.quality_check.model_dump() if result.quality_check else None,
            "passed": passed,
        }
        results.append(payload)
        if not passed:
            failures.append(payload)
    return results, failures


def evaluate_generated_cases(cases: list[GeneratedCase]) -> tuple[list[dict], list[dict]]:
    results: list[dict] = []
    failures: list[dict] = []
    for case in cases:
        result = bo_phan_loai.du_doan(case.image_bytes)
        quality = result.quality_check.model_dump() if result.quality_check else None
        if case.expectation == "quality_fail":
            passed = (
                result.review_required
                and result.decision == "abstain"
                and (
                    (bool(result.quality_check) and not result.quality_check.acceptable)
                    or result.review_reason in {"prediction_instability", "low_confidence", "image_quality"}
                )
            )
        else:
            passed = result.review_required and result.decision == "abstain"
        payload = {
            "suite": case.expectation,
            "name": case.name,
            "source_label": case.source_label,
            "predicted_label": _predict_label(result),
            "confidence": result.confidence,
            "review_required": result.review_required,
            "review_reason": result.review_reason,
            "decision": result.decision,
            "quality_check": quality,
            "top_predictions": [candidate.model_dump() for candidate in result.top_predictions],
            "passed": passed,
        }
        results.append(payload)
        if not passed:
            failures.append(payload)
    return results, failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Regression suite cho predict/quality gate.")
    parser.add_argument("--cases-per-class", type=int, default=2)
    parser.add_argument("--max-fixed-cases", type=int, default=50)
    args = parser.parse_args()

    if not bo_phan_loai.ensure_model_ready(raise_on_error=False):
        print("Model chưa sẵn sàng.")
        return 1

    fixed_cases = collect_fixed_cases(
        cases_per_class=args.cases_per_class,
        max_cases=args.max_fixed_cases,
    )
    fixed_results, fixed_failures = evaluate_fixed_cases(fixed_cases)
    quality_results, quality_failures = evaluate_generated_cases(generate_quality_cases())
    ood_results, ood_failures = evaluate_generated_cases(generate_ood_cases())

    results = fixed_results + quality_results + ood_results
    failures = fixed_failures + quality_failures + ood_failures
    summary = {
        "fixed_cases": len(fixed_results),
        "quality_cases": len(quality_results),
        "ood_cases": len(ood_results),
        "total": len(results),
        "failed": len(failures),
        "results": results,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
