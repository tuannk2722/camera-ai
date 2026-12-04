"""Validate the contracts, commissioning examples, trace matrix and local document links."""

from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from markdown_it import MarkdownIt
from openapi_spec_validator import OpenAPIV31SpecValidator
import yaml


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec"


def check_contracts():
    for filename in ("openapi.m0.yaml", "openapi.admin-sessions.yaml"):
        api = yaml.safe_load((SPEC / filename).read_text(encoding="utf-8"))
        OpenAPIV31SpecValidator(api).validate()
    schema = json.loads((SPEC / "commissioning.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    check = Draft202012Validator(schema, format_checker=FormatChecker())
    example = json.loads((SPEC / "commissioning.example.json").read_text(encoding="utf-8"))
    check.validate(example)
    select = deepcopy(example)
    select["recommendation"].update(action="SELECT", selected_id="local-cpu")
    latency = deepcopy(example)
    latency["candidates"][0]["metrics"]["display_p95_ms"] = 100
    for bad in (select, latency, dict(example, created_at="invalid"), dict(example, report_id="invalid")):
        if check.is_valid(bad):
            raise ValueError("Commissioning schema accepted an invalid fixture")


def trace_pairs(path, *, matrix):
    result = set()
    seen = set()
    req_id = r"(?!AC-)[A-Z]+-\d+"
    ac_id = r"AC-\d+"
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if not cells or not re.fullmatch(ac_id if matrix else req_id, cells[0]):
            continue
        left = cells[0]
        if left in seen:
            raise ValueError(f"{path.name}: duplicate {left}")
        seen.add(left)
        right = re.findall(req_id if matrix else ac_id, cells[1] if matrix else cells[-1])
        if not right:
            raise ValueError(f"{path.name}: missing mapping for {left}")
        for other in right:
            result.add((other, left) if matrix else (left, other))
    if not result:
        raise ValueError(f"{path.name}: missing trace table")
    return result


def check_links():
    # Include new working files during local review, while excluding venv and local state.
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md"],
        cwd=ROOT,
    )
    parser = MarkdownIt()
    for name in output.decode("utf-8").split("\0"):
        if not name:
            continue
        path = ROOT / name
        for block in parser.parse(path.read_text(encoding="utf-8")):
            for token in block.children or []:
                link = token.attrGet("href") or token.attrGet("src")
                if link:
                    url = urlsplit(link)
                    if not url.scheme and not url.netloc and url.path:
                        target = path.parent / unquote(url.path)
                        if not target.exists():
                            raise ValueError(f"{name}: missing {link}")


def main():
    check_contracts()
    requirements = trace_pairs(ROOT / "SPEC.md", matrix=False)
    cases = trace_pairs(SPEC / "VERIFICATION.md", matrix=True)
    if requirements != cases:
        raise ValueError(f"SRS/AC mismatch: {sorted(requirements ^ cases)}")
    check_links()
    print(f"PASS OpenAPI 3.1, commissioning schema + fixtures, {len(cases)} SRS/AC pairs, local Markdown paths")


if __name__ == "__main__":
    main()
