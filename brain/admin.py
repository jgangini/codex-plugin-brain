"""Owner operations available from the Brain host console."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .auth import TokenStore
from .ingest import fetch_public_text, read_source, read_stdin
from .store import Store


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m brain.admin")
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("BRAIN_DATA_DIR", "data")))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("libraries", help="List libraries")
    commands.add_parser("create", help="Create a private library").add_argument("name")
    commands.add_parser("sources", help="List sources").add_argument("library")
    ingest = commands.add_parser("add", help="Import a file, stdin or a public HTTPS page")
    ingest.add_argument("library")
    ingest.add_argument("title")
    source = ingest.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--stdin", action="store_true")
    source.add_argument("--url")
    commands.add_parser("reindex", help="Index a library in Cognee").add_argument("library")
    remove = commands.add_parser("remove", help="Remove a source from the library")
    remove.add_argument("library")
    remove.add_argument("document")
    issue = commands.add_parser("issue", help="Issue a per-library read token")
    issue.add_argument("library")
    issue.add_argument("recipient")
    issue.add_argument("--days", type=int, choices=range(1, 31), default=7)
    tokens = commands.add_parser("tokens", help="List token metadata")
    tokens.add_argument("--library")
    commands.add_parser("revoke", help="Revoke a token").add_argument("token_id")
    args = parser.parse_args()

    store = Store(args.data_dir)
    grants = TokenStore(args.data_dir)
    try:
        if getattr(args, "library", None) and not store.library(args.library):
            raise ValueError("Library was not found.")
        match args.command:
            case "libraries":
                result = store.libraries()
            case "create":
                result = store.create_library(args.name)
            case "sources":
                result = store.documents(args.library)
            case "add":
                if args.url:
                    url, text = fetch_public_text(args.url)
                else:
                    url = None
                    text = read_source(args.file) if args.file else read_stdin(sys.stdin.buffer)
                result = store.add_text(args.library, args.title, text, url)
            case "reindex":
                result = store.reindex(args.library)
            case "remove":
                result = {"removed": store.remove_document(args.library, args.document)}
            case "issue":
                if not sys.stdout.isatty():
                    raise ValueError("Issue tokens in your own interactive terminal.")
                result = grants.issue(args.library, args.recipient, ttl_seconds=args.days * 86400)
            case "tokens":
                result = grants.list(args.library)
            case "revoke":
                result = {"revoked": grants.revoke(args.token_id)}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
