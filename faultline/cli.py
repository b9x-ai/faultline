"""Faultline CLI: compare two dbt manifests and report downstream impact."""
import argparse
import sys
from faultline.core import load_manifest, assess
from faultline.comment import render_comment


def main(argv=None):
    p = argparse.ArgumentParser(prog="faultline", description="Static impact analysis for dbt PRs.")
    p.add_argument("--base", required=True, help="manifest.json from the base branch")
    p.add_argument("--head", required=True, help="manifest.json from the PR branch")
    p.add_argument("--dialect", default="postgres", help="SQL dialect (postgres, snowflake, bigquery...)")
    p.add_argument("--output", default="-", help="write comment to file, or '-' for stdout")
    p.add_argument("--fail-on-break", action="store_true", help="exit 1 if any breaking change is found")
    args = p.parse_args(argv)

    # Friendly errors instead of raw tracebacks if a manifest path is wrong.
    try:
        base = load_manifest(args.base)
        head = load_manifest(args.head)
    except FileNotFoundError as e:
        sys.stderr.write(f"faultline: could not find manifest file: {e.filename}\n")
        sys.exit(2)
    except ValueError as e:
        sys.stderr.write(f"faultline: could not read manifest ({e}). Is it a valid manifest.json?\n")
        sys.exit(2)

    result = assess(base, head, dialect=args.dialect)
    comment = render_comment(result)

    try:
        if args.output == "-":
            print(comment)
        else:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(comment)
    except BrokenPipeError:
        # Happens when output is piped into head/less and the reader closes early.
        # Normal; exit quietly without a traceback.
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0

    if args.fail_on_break and result["breaking_count"] > 0:
        sys.exit(1)
    return 0


if __name__ == "__main__":
    main()
