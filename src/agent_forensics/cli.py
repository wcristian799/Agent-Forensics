from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .backends import push_trace
from .benchmark import default_cases_path, run_benchmark
from .checkpoint import create_checkpoint, restore_checkpoint
from .corpus import evaluate_trace_corpus, fetch_swebench_rows, import_swebench, validate_corpus
from .demo import run_demo
from .diagnosis import diagnose_trace
from .doctor import run_doctor
from .exporters import export_causal_graph, export_otel, export_trace_json
from .integrity import verify_integrity, write_integrity_manifest
from .integrations import github_notify, gitlab_notify, integration_status, slack_notify, webhook_notify, write_ci_summary
from .minimize import minimize_failure
from .portability import pack_trace, unpack_trace
from .performance import cache_stats, prune_cache
from .proxy import serve_proxy
from .recorder import record_command
from .replay import replay_trace
from .schema import validate_trace
from .security import decrypt_file, encrypt_file, purge_traces, sign_file, verify_audit_log, verify_signature
from .server import serve_api
from .storage import TraceBundle
from .templates import ADAPTERS, INTEGRATIONS, write_sdk_example
from .webapp import serve_trace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="af", description="Causal debugging and deterministic replay for AI agents")
    parser.add_argument("--version", action="version", version=f"agent-forensics {__version__}")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    record = sub.add_parser("record", help="Record an agent or development command")
    record.add_argument("--name", default="agent-run")
    record.add_argument("--cwd", default=".")
    record.add_argument("--store", default=".af/traces")
    record.add_argument("--timeout", type=float, default=600)
    record.add_argument("--diagnosis-config", type=Path)
    record.add_argument("--no-workspace", action="store_true", help="Do not archive the pre-run workspace")
    record.add_argument("--checkpoint-mode", choices=["archive", "git", "oci"], default="archive")
    record.add_argument("--no-incremental", action="store_true", help="Disable content-addressed incremental snapshot cache")
    record.add_argument("--snapshot-cache", type=Path)
    record.add_argument("command", nargs=argparse.REMAINDER)

    inspect = sub.add_parser("inspect", help="Inspect trace metadata, validation and event counts")
    inspect.add_argument("trace", type=Path)
    inspect.add_argument("--json", action="store_true")

    replay = sub.add_parser("replay", help="Replay a trace from its archived workspace")
    replay.add_argument("trace", type=Path)
    replay.add_argument("--timeout", type=float, default=600)
    replay.add_argument("--keep-workspace", action="store_true")
    replay.add_argument("--allow-output-drift", action="store_true")
    replay.add_argument("--json", action="store_true")
    replay.add_argument("--sandbox", choices=["local", "docker"], default="local")
    replay.add_argument("--docker-image", default="python:3.13-slim")
    replay.add_argument("--docker-network", default="none")

    diagnose = sub.add_parser("diagnose", help="Run counterfactual interventions over context, messages and tool outputs")
    diagnose.add_argument("trace", type=Path)
    diagnose.add_argument("--trials", type=int, default=3)
    diagnose.add_argument("--timeout", type=float, default=120)
    diagnose.add_argument("--workers", type=int, default=4)
    diagnose.add_argument("--max-candidates", type=int, default=50)
    diagnose.add_argument("--no-cache", action="store_true", help="Ignore a matching previous diagnosis")
    diagnose.add_argument("--json", action="store_true")
    diagnose.add_argument("--sandbox", choices=["local", "docker"], default=None)
    diagnose.add_argument("--docker-image")
    diagnose.add_argument("--docker-network")

    minimize = sub.add_parser("minimize", help="Find a minimal failing subset with delta debugging")
    minimize.add_argument("trace", type=Path)
    minimize.add_argument("--trials", type=int, default=1)
    minimize.add_argument("--timeout", type=float, default=120)
    minimize.add_argument("--max-success-rate", type=float, default=0.0)
    minimize.add_argument("--json", action="store_true")

    benchmark = sub.add_parser("benchmark", help="Run AgentFailBench")
    benchmark.add_argument("--cases", type=Path, default=default_cases_path())
    benchmark.add_argument("--output", type=Path, default=Path("benchmark-results"))
    benchmark.add_argument("--trials", type=int, default=3)
    benchmark.add_argument("--limit", type=int)
    benchmark.add_argument("--workers", type=int, default=1)
    benchmark.add_argument("--json", action="store_true")

    demo = sub.add_parser("demo", help="Run a self-contained record, replay, diagnose and ddmin case study")
    demo.add_argument("--output", type=Path, default=Path(".af/demo"))
    demo.add_argument("--trials", type=int, default=3)
    demo.add_argument("--workers", type=int, default=4)
    demo.add_argument("--keep-workspace", action="store_true")
    demo.add_argument("--json", action="store_true")

    proxy = sub.add_parser("proxy", help="Record or replay deterministic HTTP responses")
    proxy.add_argument("--listen", default="127.0.0.1:8787")
    proxy.add_argument("--upstream")
    proxy.add_argument("--store", default=".af/proxy-traces")
    proxy.add_argument("--mode", choices=["record", "replay", "auto"], default="record")
    proxy.add_argument("--cassette", type=Path)

    web = sub.add_parser("web", help="Open the single-trace dependency-free explorer")
    web.add_argument("trace", type=Path)
    web.add_argument("--listen", default="127.0.0.1:8765")

    server = sub.add_parser("server", help="Serve the trace inventory, REST API and web dashboard")
    server.add_argument("--store", default=".af/traces")
    server.add_argument("--listen", default="127.0.0.1:8765")
    server.add_argument("--token", default=os.environ.get("AF_SERVER_TOKEN"))
    server.add_argument("--allow-execution", action="store_true", help="Enable replay/diagnose API endpoints")

    checkpoint = sub.add_parser("checkpoint", help="Create or restore archive, Git or OCI checkpoints")
    checkpoint_sub = checkpoint.add_subparsers(dest="checkpoint_action", required=True)
    checkpoint_create = checkpoint_sub.add_parser("create")
    checkpoint_create.add_argument("source", type=Path)
    checkpoint_create.add_argument("destination", type=Path)
    checkpoint_create.add_argument("--mode", choices=["archive", "git", "oci"], default="archive")
    checkpoint_restore = checkpoint_sub.add_parser("restore")
    checkpoint_restore.add_argument("checkpoint", type=Path)
    checkpoint_restore.add_argument("destination", type=Path)
    checkpoint_restore.add_argument("--mode", choices=["archive", "git", "oci"])

    export = sub.add_parser("export", help="Export trace JSON, causal graph or OpenTelemetry OTLP JSON")
    export.add_argument("trace", type=Path)
    export.add_argument("--format", choices=["json", "graph", "otel"], required=True)
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--endpoint")
    export.add_argument("--service-name", default="agent-forensics")

    pack = sub.add_parser("pack", help="Create an integrity-verified portable .aftrace archive")
    pack.add_argument("trace", type=Path)
    pack.add_argument("--output", type=Path, required=True)

    unpack = sub.add_parser("unpack", help="Import a portable .aftrace archive into a trace store")
    unpack.add_argument("archive", type=Path)
    unpack.add_argument("--store", type=Path, default=Path(".af/traces"))
    unpack.add_argument("--overwrite", action="store_true")

    verify = sub.add_parser("verify", help="Verify trace schema and cryptographic artifact integrity")
    verify.add_argument("trace", type=Path)
    verify.add_argument("--refresh", action="store_true", help="Regenerate integrity.json before verification")
    verify.add_argument("--strict-untracked", action="store_true")
    verify.add_argument("--json", action="store_true")

    validate = sub.add_parser("validate", help="Validate the stable trace schema")
    validate.add_argument("trace", type=Path)
    validate.add_argument("--strict", action="store_true")
    validate.add_argument("--json", action="store_true")

    upload = sub.add_parser("upload", help="Push a trace to local, S3 or PostgreSQL storage")
    upload.add_argument("trace", type=Path)
    upload.add_argument("--backend", choices=["local", "s3", "postgres"], required=True)
    upload.add_argument("--destination")
    upload.add_argument("--bucket")
    upload.add_argument("--prefix", default="agent-forensics")
    upload.add_argument("--dsn", default=os.environ.get("AF_DATABASE_URL"))
    upload.add_argument("--endpoint-url", default=os.environ.get("AF_S3_ENDPOINT_URL"), help="S3-compatible endpoint such as MinIO")
    upload.add_argument("--region", default=os.environ.get("AWS_REGION"))

    corpus = sub.add_parser("corpus", help="Import, validate and evaluate real-world trace corpora")
    corpus_sub = corpus.add_subparsers(dest="corpus_action", required=True)
    fetch = corpus_sub.add_parser("fetch")
    fetch.add_argument("--output", type=Path, required=True)
    fetch.add_argument("--dataset", default="SWE-bench/SWE-bench_Lite")
    fetch.add_argument("--split", default="test")
    fetch.add_argument("--offset", type=int, default=0)
    fetch.add_argument("--length", type=int, default=100)
    imp = corpus_sub.add_parser("import-swebench")
    imp.add_argument("source", type=Path)
    imp.add_argument("--output", type=Path, required=True)
    imp.add_argument("--limit", type=int)
    val = corpus_sub.add_parser("validate")
    val.add_argument("corpus", type=Path)
    val.add_argument("--json", action="store_true")
    eva = corpus_sub.add_parser("evaluate")
    eva.add_argument("corpus", type=Path)
    eva.add_argument("--trials", type=int, default=3)
    eva.add_argument("--timeout", type=float, default=120)
    eva.add_argument("--json", action="store_true")

    integrations = sub.add_parser("integrations", help="Send a diagnosis to GitHub, GitLab, Slack, CI or a generic webhook")
    integrations_sub = integrations.add_subparsers(dest="integration_action", required=True)
    gh = integrations_sub.add_parser("github")
    gh.add_argument("trace", type=Path); gh.add_argument("--repo", required=True); gh.add_argument("--issue", type=int); gh.add_argument("--title"); gh.add_argument("--token", default=os.environ.get("GITHUB_TOKEN")); gh.add_argument("--api-url", default="https://api.github.com")
    gl = integrations_sub.add_parser("gitlab")
    gl.add_argument("trace", type=Path); gl.add_argument("--project", required=True); gl.add_argument("--issue", required=True, type=int); gl.add_argument("--token", default=os.environ.get("GITLAB_TOKEN")); gl.add_argument("--api-url", default="https://gitlab.com/api/v4")
    sl = integrations_sub.add_parser("slack")
    sl.add_argument("trace", type=Path); sl.add_argument("--webhook-url", default=os.environ.get("SLACK_WEBHOOK_URL"))
    wh = integrations_sub.add_parser("webhook")
    wh.add_argument("trace", type=Path); wh.add_argument("--url", required=True); wh.add_argument("--header", action="append", default=[])
    ci = integrations_sub.add_parser("ci-summary")
    ci.add_argument("trace", type=Path); ci.add_argument("--output", type=Path)
    integration_status_parser = integrations_sub.add_parser("status", help="Show local availability and configuration of every integration")
    integration_status_parser.add_argument("--json", action="store_true")

    security = sub.add_parser("security", help="Encrypt, sign, verify audit logs and apply trace-retention policies")
    security_sub = security.add_subparsers(dest="security_action", required=True)
    enc = security_sub.add_parser("encrypt"); enc.add_argument("source", type=Path); enc.add_argument("--output", type=Path, required=True); enc.add_argument("--passphrase", default=os.environ.get("AF_PASSPHRASE"))
    dec = security_sub.add_parser("decrypt"); dec.add_argument("source", type=Path); dec.add_argument("--output", type=Path, required=True); dec.add_argument("--passphrase", default=os.environ.get("AF_PASSPHRASE"))
    sig = security_sub.add_parser("sign"); sig.add_argument("source", type=Path); sig.add_argument("--output", type=Path); sig.add_argument("--secret", default=os.environ.get("AF_SIGNING_SECRET"))
    vsig = security_sub.add_parser("verify-signature"); vsig.add_argument("source", type=Path); vsig.add_argument("signature", type=Path); vsig.add_argument("--secret", default=os.environ.get("AF_SIGNING_SECRET"))
    vaudit = security_sub.add_parser("verify-audit"); vaudit.add_argument("audit_log", type=Path)
    purge = security_sub.add_parser("purge"); purge.add_argument("--store", type=Path, default=Path(".af/traces")); purge.add_argument("--older-than-days", type=int, required=True); purge.add_argument("--dry-run", action="store_true")

    cache = sub.add_parser("cache", help="Inspect or prune the incremental workspace snapshot cache")
    cache_sub = cache.add_subparsers(dest="cache_action", required=True)
    cs = cache_sub.add_parser("stats"); cs.add_argument("--root", type=Path, default=Path(".af/cache/workspaces"))
    cp = cache_sub.add_parser("prune"); cp.add_argument("--root", type=Path, default=Path(".af/cache/workspaces")); cp.add_argument("--max-bytes", type=int, required=True)

    doctor = sub.add_parser("doctor", help="Check runtime, tools and writable storage")
    doctor.add_argument("--store", default=".af/traces")
    doctor.add_argument("--strict", action="store_true", help="Fail if optional tools are unavailable")
    doctor.add_argument("--json", action="store_true")

    sdk = sub.add_parser("sdk", help="List adapters or scaffold SDK instrumentation")
    sdk_sub = sdk.add_subparsers(dest="sdk_action", required=True)
    sdk_sub.add_parser("adapters", help="List built-in duck-typed adapters")
    sdk_sub.add_parser("integrations", help="List notification, telemetry and storage integrations")
    sdk_example = sdk_sub.add_parser("example", help="Write a runnable instrumentation example")
    sdk_example.add_argument("--output", type=Path, default=Path("agent_forensics_instrumentation.py"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.subcommand == "record":
            command = list(args.command)
            if command and command[0] == "--":
                command = command[1:]
            if not command:
                raise ValueError("Provide a command after --, for example: af record -- python3 agent.py")
            config = json.loads(args.diagnosis_config.read_text(encoding="utf-8")) if args.diagnosis_config else None
            bundle = record_command(
                command,
                name=args.name,
                cwd=args.cwd,
                store=args.store,
                timeout=args.timeout,
                diagnosis_config=config,
                archive=not args.no_workspace,
                checkpoint_mode=args.checkpoint_mode,
                incremental_snapshot=not args.no_incremental,
                snapshot_cache=args.snapshot_cache,
            )
            manifest = bundle.load_manifest()
            print(f"Trace: {bundle.path}")
            print(f"Status: {manifest.status} (exit={manifest.exit_code}, {manifest.duration_ms} ms)")
            return int(manifest.exit_code or 0)

        if args.subcommand == "inspect":
            bundle = TraceBundle(args.trace)
            manifest = bundle.load_manifest()
            events = bundle.load_events()
            by_type: dict[str, int] = {}
            for event in events:
                by_type[event.type] = by_type.get(event.type, 0) + 1
            value = {
                "manifest": manifest.to_dict(),
                "event_count": len(events),
                "events_by_type": by_type,
                "artifacts": sorted(path.name for path in bundle.path.iterdir()),
                "validation": validate_trace(bundle.path).to_dict(),
                "integrity": verify_integrity(bundle.path).to_dict(),
            }
            if args.json:
                print(json.dumps(value, indent=2, ensure_ascii=False))
            else:
                print(f"{manifest.trace_id}: {manifest.status}, exit={manifest.exit_code}, events={len(events)}")
                for key, count in sorted(by_type.items()):
                    print(f"  {key}: {count}")
                print(f"  schema: {'valid' if value['validation']['valid'] else 'invalid'}")
                print(f"  integrity: {'valid' if value['integrity']['valid'] else 'invalid'}")
            return 0

        if args.subcommand == "replay":
            result = replay_trace(args.trace, timeout=args.timeout, keep_workspace=args.keep_workspace, sandbox=args.sandbox, docker_image=args.docker_image, docker_network=args.docker_network)
            if args.json:
                print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Replay exit={result.exit_code}; exit match={result.exit_code_matches}; stdout match={result.stdout_matches}")
                if result.workspace:
                    print(f"Workspace: {result.workspace}")
            exact = result.exit_code_matches and (result.stdout_matches or args.allow_output_drift)
            return 0 if exact else 2

        if args.subcommand == "diagnose":
            report = diagnose_trace(
                args.trace,
                trials=args.trials,
                timeout=args.timeout,
                workers=args.workers,
                max_candidates=args.max_candidates,
                use_cache=not args.no_cache,
                sandbox=args.sandbox, docker_image=args.docker_image, docker_network=args.docker_network,
            )
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                suffix = " [cached]" if report.cached else ""
                print(f"Baseline success: {report.baseline_success_rate:.1%}{suffix}")
                print(f"Top cause: {report.top_cause or 'not found'} [{report.top_cause_type or '-'}] (confidence={report.top_confidence:.3f})")
                for item in report.interventions[:5]:
                    print(f"  {item.target_id}:{item.kind} [{item.target_type}] success={item.success_rate:.1%} lift={item.causal_lift:+.1%}")
            return 0 if report.top_cause else 3

        if args.subcommand == "minimize":
            report = minimize_failure(args.trace, trials=args.trials, timeout=args.timeout, max_success_rate=args.max_success_rate)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Minimal failing inputs: {report.minimal_inputs}/{report.original_inputs} ({report.reduction_ratio:.1%} removed)")
                for item in report.selected:
                    print(f"  {item['target_id']} [{item['event_type']}]")
            return 0

        if args.subcommand == "benchmark":
            report = run_benchmark(args.cases, output_dir=args.output, trials=args.trials, limit=args.limit, workers=args.workers)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Cases: {report.cases}")
                print(f"Counterfactual top-1: {report.causal_top1_accuracy:.1%}")
                print(f"Heuristic top-1: {report.heuristic_top1_accuracy:.1%}")
                print(f"Report: {args.output.resolve() / 'report.md'}")
            return 0 if report.causal_top1_accuracy == 1.0 else 4

        if args.subcommand == "demo":
            report = run_demo(output=args.output, trials=args.trials, workers=args.workers, keep_workspace=args.keep_workspace)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Trace: {report.trace}")
                print(f"Original exit: {report.original_exit_code}; exact replay: {report.replay_exit_match and report.replay_stdout_match}")
                print(f"Top cause: {report.top_cause} [{report.top_cause_type}]")
                print(f"Success: {report.baseline_success_rate:.1%} -> {report.best_success_rate:.1%} (lift {report.causal_lift:+.1%})")
                print(f"ddmin: {report.original_inputs} -> {report.minimal_inputs} inputs ({report.reduction_ratio:.1%} removed)")
                print(f"Report: {(args.output / 'demo-report.json').resolve()}")
            valid = (
                report.original_exit_code != 0
                and report.replay_exit_match
                and report.replay_stdout_match
                and report.top_cause == "ctx-stale-api-cache"
                and report.best_success_rate == 1.0
            )
            return 0 if valid else 7

        if args.subcommand == "proxy":
            serve_proxy(args.listen, args.upstream, args.store, mode=args.mode, cassette_path=args.cassette)
            return 0

        if args.subcommand == "web":
            serve_trace(args.trace, args.listen)
            return 0

        if args.subcommand == "server":
            serve_api(args.listen, store=args.store, token=args.token, allow_execution=args.allow_execution)
            return 0

        if args.subcommand == "checkpoint":
            if args.checkpoint_action == "create":
                info = create_checkpoint(args.source, args.destination, mode=args.mode)
            else:
                info = restore_checkpoint(args.checkpoint, args.destination, mode=args.mode)
            print(json.dumps(info.to_dict(), indent=2, ensure_ascii=False))
            return 0

        if args.subcommand == "export":
            if args.format == "json":
                export_trace_json(args.trace, args.output)
            elif args.format == "graph":
                export_causal_graph(args.trace, args.output)
            else:
                export_otel(args.trace, args.output, endpoint=args.endpoint, service_name=args.service_name)
            print(args.output.resolve())
            return 0

        if args.subcommand == "pack":
            print(pack_trace(args.trace, args.output))
            return 0

        if args.subcommand == "unpack":
            print(unpack_trace(args.archive, args.store, overwrite=args.overwrite).path)
            return 0

        if args.subcommand == "verify":
            if args.refresh:
                write_integrity_manifest(args.trace)
            schema_report = validate_trace(args.trace, strict=True)
            integrity_report = verify_integrity(args.trace, allow_untracked=not args.strict_untracked)
            value = {"valid": schema_report.valid and integrity_report.valid, "schema": schema_report.to_dict(), "integrity": integrity_report.to_dict()}
            if args.json:
                print(json.dumps(value, indent=2, ensure_ascii=False))
            else:
                print(f"Schema: {'valid' if schema_report.valid else 'invalid'}")
                print(f"Integrity: {'valid' if integrity_report.valid else 'invalid'} ({integrity_report.checked} files checked)")
                for item in integrity_report.modified:
                    print(f"  modified: {item}")
                for item in integrity_report.missing:
                    print(f"  missing: {item}")
            return 0 if value["valid"] else 5

        if args.subcommand == "validate":
            report = validate_trace(args.trace, strict=args.strict)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Trace schema: {'valid' if report.valid else 'invalid'}; events={report.event_count}; version={report.schema_version}")
                for issue in report.issues:
                    print(f"  {issue.level}: {issue.code}: {issue.message}")
            return 0 if report.valid else 5

        if args.subcommand == "upload":
            location = push_trace(args.trace, backend=args.backend, destination=args.destination, bucket=args.bucket, prefix=args.prefix, dsn=args.dsn, endpoint_url=args.endpoint_url, region=args.region)
            print(location)
            return 0

        if args.subcommand == "integrations":
            if args.integration_action == "status":
                checks = integration_status()
                value = {"integrations": [item.to_dict() for item in checks]}
                if args.json:
                    print(json.dumps(value, indent=2, ensure_ascii=False))
                else:
                    for item in checks:
                        availability = "available" if item.available else "missing"
                        configuration = "configured" if item.configured else "not configured"
                        print(f"{item.category:15} {item.name:24} {availability:9} {configuration:14} {item.detail}")
                return 0
            if args.integration_action == "github":
                result = github_notify(args.trace, repo=args.repo, token=args.token, issue=args.issue, title=args.title, api_url=args.api_url)
                print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            elif args.integration_action == "gitlab":
                result = gitlab_notify(args.trace, project=args.project, issue=args.issue, token=args.token, api_url=args.api_url)
                print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            elif args.integration_action == "slack":
                result = slack_notify(args.trace, webhook_url=args.webhook_url)
                print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            elif args.integration_action == "webhook":
                headers = dict(item.split("=", 1) for item in args.header)
                result = webhook_notify(args.trace, url=args.url, headers=headers)
                print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(write_ci_summary(args.trace, args.output))
            return 0

        if args.subcommand == "security":
            if args.security_action in {"encrypt", "decrypt"} and not args.passphrase:
                raise ValueError("Provide --passphrase or AF_PASSPHRASE")
            if args.security_action == "encrypt": print(encrypt_file(args.source, args.output, args.passphrase))
            elif args.security_action == "decrypt": print(decrypt_file(args.source, args.output, args.passphrase))
            elif args.security_action == "sign":
                if not args.secret: raise ValueError("Provide --secret or AF_SIGNING_SECRET")
                print(sign_file(args.source, args.secret, output=args.output))
            elif args.security_action == "verify-signature":
                if not args.secret: raise ValueError("Provide --secret or AF_SIGNING_SECRET")
                valid = verify_signature(args.source, args.signature, args.secret); print("valid" if valid else "invalid"); return 0 if valid else 5
            elif args.security_action == "verify-audit":
                value = verify_audit_log(args.audit_log); print(json.dumps(value, indent=2)); return 0 if value["valid"] else 5
            else:
                print(json.dumps(purge_traces(args.store, older_than_days=args.older_than_days, dry_run=args.dry_run), indent=2))
            return 0

        if args.subcommand == "cache":
            value = cache_stats(args.root) if args.cache_action == "stats" else prune_cache(args.root, max_bytes=args.max_bytes)
            print(json.dumps(value, indent=2))
            return 0

        if args.subcommand == "corpus":
            if args.corpus_action == "fetch":
                print(fetch_swebench_rows(args.output, dataset=args.dataset, split=args.split, offset=args.offset, length=args.length))
            elif args.corpus_action == "import-swebench":
                cases = import_swebench(args.source, args.output, limit=args.limit)
                print(f"Imported {len(cases)} cases -> {args.output}")
            elif args.corpus_action == "validate":
                cases = validate_corpus(args.corpus)
                value = {"cases": len(cases), "repositories": sorted({case.repository for case in cases})}
                print(json.dumps(value, indent=2, ensure_ascii=False) if args.json else f"Valid corpus: {len(cases)} cases")
            else:
                report = evaluate_trace_corpus(args.corpus, trials=args.trials, timeout=args.timeout)
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False) if args.json else f"Evaluated {report.evaluable_traces}/{report.cases}; top-1={report.top1_accuracy:.1%}")
            return 0

        if args.subcommand == "doctor":
            report = run_doctor(args.store)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(f"Agent Forensics {report.version} on {report.platform}")
                for check in report.checks:
                    marker = "OK" if check.ok else "FAIL"
                    optional = " (optional)" if not check.required else ""
                    print(f"[{marker}] {check.name}{optional}: {check.detail}")
            strict_ok = report.healthy and (not args.strict or all(check.ok for check in report.checks))
            return 0 if strict_ok else 6

        if args.subcommand == "sdk":
            if args.sdk_action == "adapters":
                print("\n".join(ADAPTERS))
            elif args.sdk_action == "integrations":
                print("\n".join(INTEGRATIONS))
            else:
                print(write_sdk_example(args.output))
            return 0
    except (ValueError, FileNotFoundError, FileExistsError, json.JSONDecodeError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
