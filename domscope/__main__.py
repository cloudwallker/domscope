"""Command-line interface: python -m domscope audit ..."""
import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .audit import AuditError, audit_manifest
from .manifest import ManifestError, load_manifest
from .split_profile import cross_split_paths, summarize
from .report import ReportError, write_report


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Offline HTML representation auditing; no model or network access.")
    parser.add_argument("--version", action="version", version=f"DOMScope {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Audit local HTML pages and write a new report bundle")
    audit.add_argument("--manifest", required=True, type=Path)
    audit.add_argument("--out", required=True, type=Path)
    audit.add_argument("--max-bytes", type=positive_int, default=2097152)
    audit.add_argument("--max-samples", type=positive_int, default=5000)
    audit.add_argument("--max-nodes", type=positive_int, default=50000)
    audit.add_argument("--fail-on-excluded", action="store_true",
                       help="Write the report and exit 1 when any sample was excluded.")
    profile = commands.add_parser("profile", help="Inspect label balance without reading HTML")
    profile.add_argument("--manifest", type=Path, required=True)
    profile.add_argument("--max-samples", type=positive_int, default=5000)
    profile.add_argument("--by-source", action="store_true", help="Group splits by data source")
    profile.add_argument("--label-gaps", action="store_true",
                         help="List labels observed elsewhere but absent in each split")
    check = commands.add_parser("check-splits", help="Find HTML paths shared by multiple splits")
    check.add_argument("--manifest", type=Path, required=True)
    check.add_argument("--max-samples", type=positive_int, default=5000)
    check.add_argument("--by-hostname", action="store_true",
                       help="Compare declared hostnames instead of paths, skipping blank names")
    args = parser.parse_args(argv)
    try:
        if args.command == "check-splits":
            samples = load_manifest(args.manifest, max_samples=args.max_samples)
            conflicts = cross_split_paths(samples, by_hostname=args.by_hostname)
            count = "shared_hostnames" if args.by_hostname else "shared_paths"
            print(json.dumps({count: len(conflicts), "groups": conflicts}, indent=2))
            return 1 if conflicts else 0
        if args.command == "profile":
            samples = load_manifest(args.manifest, max_samples=args.max_samples)
            def profile_group(group):
                result = summarize(group)
                if args.label_gaps:
                    labels = {key for row in result.values() for key in row["labels"]}
                    for row in result.values():
                        row["missing_labels"] = sorted(labels.difference(row["labels"]))
                return result

            if args.by_source:
                groups = {}
                for sample in samples:
                    groups.setdefault(sample.source, []).append(sample)
                profile_data = {source: profile_group(group) for source, group in sorted(groups.items())}
            else:
                profile_data = profile_group(samples)
            print(json.dumps(profile_data, indent=2))
            return 0
        result = audit_manifest(args.manifest, max_bytes=args.max_bytes,
                                max_samples=args.max_samples, max_nodes=args.max_nodes)
        write_report(result, args.out)
    except (AuditError, ManifestError, ReportError) as exc:
        print(f"DOMScope: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("DOMScope: input or output could not be accessed; check paths and permissions.", file=sys.stderr)
        return 2
    counts = result.summary["counts"]
    print(f"DOMScope: {counts['valid']} valid / {counts['input']} input; {counts['excluded']} excluded.")
    print(f"Report written. Data kind: {result.summary['data_kind']}. Open summary.json in the viewer.")
    return int(args.fail_on_excluded and counts['excluded'] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
