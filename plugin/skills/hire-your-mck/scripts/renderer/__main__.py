"""Usage: python -m renderer <spec.json> [--out DIR] [--theme navy] [--font-pair arial]"""
import argparse
import json
import os
import pathlib
import sys

from . import pptx_render, tokens, xlsx_render

_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA_PATHS = (_ROOT / "storyline.schema.json", _ROOT / "docs/spec/storyline.schema.json")  # skill build, repo
MAX_ERRORS_SHOWN = 10
EXIT_INVALID_SPEC = 2


def schema_errors(spec):
    """Schema violations as text lines; None when the schema cannot be checked (jsonschema or the file missing).
    The renderer trusts enums and types from the schema, so a spec is checked before anything is drawn."""
    path = next((p for p in SCHEMA_PATHS if p.exists()), None)
    try:
        import jsonschema
    except ImportError:
        return None
    if path is None:
        return None
    with open(path, encoding="utf-8") as f:
        validator = jsonschema.Draft202012Validator(json.load(f))
    errs = sorted(validator.iter_errors(spec), key=lambda e: list(map(str, e.path)))
    return [f"{'/'.join(map(str, e.path))}: {e.message[:160]}" for e in errs]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m renderer")
    ap.add_argument("spec")
    ap.add_argument("--out", default="output")
    ap.add_argument("--theme", default=None, help="Overrides meta.theme")
    ap.add_argument("--font-pair", default=None, help="Overrides meta.font_pair")
    ap.add_argument("--no-schema-check", action="store_true", help="Render a spec that does not pass the schema")
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    if not args.no_schema_check:
        errs = schema_errors(spec)
        if errs is None:
            print("warn: schema not checked (pip install jsonschema)", file=sys.stderr)
        elif errs:
            for e in errs[:MAX_ERRORS_SHOWN]:
                print("schema:", e, file=sys.stderr)
            print(f"{len(errs)} schema error(s); fix the spec or pass --no-schema-check", file=sys.stderr)
            return EXIT_INVALID_SPEC
    os.makedirs(args.out, exist_ok=True)
    base = os.path.splitext(os.path.basename(args.spec))[0]
    deck = pptx_render.render(spec, os.path.join(args.out, base + ".pptx"), args.theme, args.font_pair)
    tok = tokens.resolve(deck["theme"])
    book = xlsx_render.render(spec, os.path.join(args.out, base + "-sources.xlsx"), tok["primary"])
    print(f"{deck['path']}  ({deck['slides']} slides, theme {deck['theme']}, fonts {deck['font_pair']})")
    print(f"{book['path']}  ({book['sheets']} sheets)")
    for w in deck["warnings"]:
        print("warn:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
