import asyncio
import io
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from brain.ingest import MAX_SOURCE_BYTES, _public_addresses, public_source_url, read_source, read_stdin
from brain.store import Store, _run_engine


class StoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(temporary.name)
        self.first = self.store.create_library("Referencias")["id"]
        self.second = self.store.create_library("Otro proyecto")["id"]

    def test_exact_utf8_passage_and_scope(self):
        contents = "   Références 🌎 sobre PageIndex.\r\nLa indexación usa un árbol."
        document = self.store.add_text(self.first, "Ejemplo", contents)["id"]
        self.store.add_text(self.second, "Private title", "PageIndex only in this second project.")
        result = self.store.search(self.first, "indexacion")
        self.assertEqual(len(result), 1)
        passage = result[0]
        self.assertEqual(passage["document"], document)
        start, length = passage["offset"], passage["length"]
        self.assertEqual(contents.encode()[start:start + length].decode(), passage["excerpt"])
        self.assertEqual(self.store.read(self.first, document, passage["passage"]), passage)
        self.assertIsNone(self.store.read(self.second, document, passage["passage"]))
        self.assertFalse(self.store.remove_document(self.second, document))

    def test_duplicate_and_removal_survive_reopen(self):
        first = self.store.add_text(self.first, "Paper", "Introduces a new term, graphene.")
        duplicate = self.store.add_text(self.first, "Paper", "Introduces a new term, graphene.")
        self.assertFalse(duplicate["created"])
        self.assertEqual(duplicate["id"], first["id"])
        self.assertEqual(len(self.store.documents(self.first)), 1)
        self.assertTrue(self.store.remove_document(self.first, first["id"]))
        reopened = Store(self.store.data_dir)
        self.assertEqual(reopened.search(self.first, "graphene"), [])
        self.assertEqual(reopened.documents(self.first), [])

    def test_lexical_status_on_no_match_and_cognee_failure(self):
        result = self.store.search_with_status(self.first, "unmatched")
        self.assertEqual(result, {"results": [], "retrieval": "lexical", "status": "disabled"})
        self.store.semantic = True
        self.store.add_text(self.first, "Reference", "A relevant paragraph.")
        self.assertEqual(self.store.search_with_status(self.first, "relevant")["status"], "pending")
        with patch.object(self.store, "_engine", side_effect=[True, None]):
            self.assertEqual(self.store.reindex(self.first), {"status": "ready"})
            result = self.store.search_with_status(self.first, "relevant")
        self.assertEqual((result["retrieval"], result["status"]), ("lexical", "unavailable"))
        self.assertEqual(len(result["results"]), 1)

    def test_semantic_ranking_delivers_only_canonical_passages_in_scope(self):
        self.store.add_text(self.first, "Allowed", "An allowed result.")
        self.store.add_text(self.second, "Elsewhere", "An unrelated result.")
        allowed = self.store.search(self.first, "allowed")[0]
        elsewhere = self.store.search(self.second, "unrelated")[0]
        self.store.semantic = True
        with patch.object(self.store, "_engine", side_effect=[True, [elsewhere["passage"], allowed["passage"]]]):
            self.assertEqual(self.store.reindex(self.first), {"status": "ready"})
            result = self.store.search_with_status(self.first, "not a literal match")
        self.assertEqual((result["retrieval"], result["status"]), ("cognee", "ready"))
        self.assertEqual(result["results"], [allowed])

    def test_reindex_concurrent_new_source_keeps_semantic_index_pending(self):
        self.store.semantic = True
        self.store.add_text(self.first, "Initial", "An initial source.")

        def index_while_editing(*_arguments):
            self.store.add_text(self.first, "New", "An import completed during indexing.")
            return True

        with patch.object(self.store, "_engine", side_effect=index_while_editing):
            self.assertEqual(self.store.reindex(self.first), {"status": "pending"})
        self.assertEqual(self.store.search_with_status(self.first, "completed")["status"], "pending")

    def test_official_adapter_passes_exact_dataset_to_cognee(self):
        self.store.add_text(self.first, "Title", "Exact passage.")
        record = self.store.search(self.first, "exact")[0]
        vendor = SimpleNamespace(
            remember=AsyncMock(return_value=True),
            SearchType=SimpleNamespace(CHUNKS="raw-chunks"),
            recall=AsyncMock(return_value=[SimpleNamespace(text=f"BrainPassage:{record['passage']}\nExact passage.")]),
            datasets=SimpleNamespace(list_datasets=AsyncMock(return_value=[]), empty_dataset=AsyncMock()),
        )
        request = {"action": "reindex", "library": self.first, "data": str(self.store.data_dir)}
        initialize = AsyncMock()
        vendor_modules = {
            "cognee": vendor,
            "cognee.modules.engine.operations.setup": SimpleNamespace(setup=initialize),
        }
        with patch.dict(sys.modules, vendor_modules), patch.dict(os.environ):
            self.assertTrue(asyncio.run(_run_engine(request)))
            request.update({"action": "search", "query": "find", "limit": 3})
            self.assertEqual(asyncio.run(_run_engine(request)), [record["passage"]])
        initialize.assert_awaited_once()
        vendor.remember.assert_awaited_once_with(
            [f"BrainPassage:{record['passage']}\nTitle\n\nExact passage."],
            dataset_name="brain_" + self.first, self_improvement=False,
        )
        vendor.recall.assert_awaited_once_with(
            "find", query_type="raw-chunks", datasets=["brain_" + self.first], only_context=True, top_k=3,
        )


class ImportTests(unittest.TestCase):
    def test_html_import_strips_active_markup_and_preserves_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "docs.html"
            path.write_text("<head><style>hidden</style></head><h1>Guía</h1><p>Visible &amp; useful.</p>",
                            encoding="utf-8")
            self.assertEqual(read_source(path), "Guía\nVisible & useful.")
        self.assertEqual(read_stdin(io.BytesIO("Página".encode())), "Página")

    def test_import_reads_bounded_text(self):
        with self.assertRaises(ValueError):
            read_stdin(io.BytesIO(b"A" * (MAX_SOURCE_BYTES + 1)))

    def test_port_scheme_and_credentials_are_not_citations(self):
        self.assertEqual(public_source_url("https://example.com/docs#mark"), "https://example.com/docs")
        public_host = "example.com"
        for url in ("http://example.com/", f"https://reader:placeholder@{public_host}/", "https://example.com:8443/",
                    "https://example.com/?signed=1", "https://localhost/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                public_source_url(url)

    def test_dns_requires_public_address_set(self):
        def address(ip):
            return (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, 443))

        with patch("brain.ingest.socket.getaddrinfo", return_value=[address("93.184.215.14")]):
            self.assertEqual(_public_addresses("example.com"), ["93.184.215.14"])
        with patch("brain.ingest.socket.getaddrinfo",
                   return_value=[address("93.184.215.14"), address("192.168.1.1")]):
            with self.assertRaises(ValueError):
                _public_addresses("example.com")


if __name__ == "__main__":
    unittest.main()
