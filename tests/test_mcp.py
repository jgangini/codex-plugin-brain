import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from brain.auth import TokenStore


class TokenTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tokens = TokenStore(self.temp.name)

    def test_one_library_of_read_access_expires_and_token_is_not_persisted(self):
        library = "1" * 32
        with mock.patch("brain.auth.time.time", return_value=100):
            grant = self.tokens.issue(library, "Reader", ttl_seconds=2)
        self.assertNotEqual(grant["id"], grant["token"])
        self.assertNotIn("token", self.tokens.list()[0])
        self.assertNotIn("token_digest", self.tokens.list()[0])
        with closing(sqlite3.connect(Path(self.temp.name) / "tokens.sqlite3")) as connection:
            stored = connection.execute("SELECT token_digest FROM access_grants").fetchone()[0]
        self.assertEqual(stored, hashlib.sha256(grant["token"].encode("ascii")).hexdigest())
        with mock.patch("brain.auth.time.time", return_value=101):
            self.assertEqual(self.tokens.authenticate(grant["token"]).library_id, library)
        with mock.patch("brain.auth.time.time", return_value=102):
            self.assertIsNone(self.tokens.authenticate(grant["token"]))

    def test_revocation_is_immediate_and_does_not_affect_other_grants(self):
        first = self.tokens.issue("1" * 32, "Reader one")
        second = self.tokens.issue("1" * 32, "Reader two")
        self.assertTrue(self.tokens.revoke(first["id"]))
        self.assertFalse(self.tokens.revoke(first["id"]))
        self.assertIsNone(self.tokens.authenticate(first["token"]))
        self.assertIsNotNone(self.tokens.authenticate(second["token"]))


class StreamableMcpTests(TestCase):
    def setUp(self):
        from starlette.testclient import TestClient

        from brain.server import create_app
        from brain.store import Store

        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        store = Store(self.temp.name)
        self.library = store.create_library("Shared guides")
        self.private = store.create_library("Private guides")
        store.add_text(
            self.library["id"], "Pipeline notes",
            "Celestial is a pipeline. It writes Markdown and indexes document trees.",
        )
        store.add_text(
            self.private["id"], "Private notes",
            "Celestial is a private account. This description belongs to a different library.",
        )
        self.tokens = TokenStore(self.temp.name)
        self.shared_grant = self.tokens.issue(self.library["id"], "Shared reader")
        self.private_grant = self.tokens.issue(self.private["id"], "Private reader")
        self.client = self.enterContext(TestClient(
            create_app(self.temp.name, allowed_hosts=("brain.example.test",)),
            base_url="https://brain.example.test",
        ))

    def headers(self, grant=None):
        return {
            "Authorization": "Bearer " + (grant or self.shared_grant)["token"],
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
        }

    def rpc(self, method, params=None, grant=None, extra_headers=None):
        return self.client.post(
            "/mcp",
            headers={**self.headers(grant), **(extra_headers or {})},
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        )

    def call(self, name, arguments=None, grant=None):
        return self.rpc(
            "tools/call", {"name": name, "arguments": arguments or {}}, grant,
        ).json()["result"]

    def test_protocol_initialization_and_tools_are_stateless_and_read_only(self):
        unauthenticated = self.client.post("/mcp")
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(unauthenticated.headers["cache-control"], "no-store")
        initialized = self.rpc("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "brain-test", "version": "1"},
        })
        self.assertEqual(initialized.status_code, 200)
        self.assertNotIn("mcp-session-id", initialized.headers)
        tools = self.rpc("tools/list").json()["result"]["tools"]
        self.assertEqual({item["name"] for item in tools}, {
            "brain_library", "brain_search", "brain_read",
        })
        for item in tools:
            self.assertTrue(item["annotations"]["readOnlyHint"])
            self.assertNotIn("library_id", item["inputSchema"]["properties"])

    def test_scope_is_bound_to_grant_and_exact_citations_open_only_inside_the_library(self):
        own = self.call("brain_library")["structuredContent"]
        self.assertEqual(own["id"], self.library["id"])
        search = self.call("brain_search", {"query": "celestial"})["structuredContent"]
        self.assertTrue(search["results"])
        self.assertIn(search["retrieval"], {"cognee", "lexical"})
        match = search["results"][0]
        self.assertEqual(match["title"], "Pipeline notes")
        opened = self.call("brain_read", {
            "document": match["document"],
            "passage": match["passage"],
        })["structuredContent"]
        self.assertEqual(opened["excerpt"], match["excerpt"])

        private = self.call("brain_search", {"query": "celestial"}, self.private_grant)
        match = private["structuredContent"]["results"][0]
        rejected = self.call("brain_read", {
            "document": match["document"],
            "passage": match["passage"],
        })
        self.assertTrue(rejected["isError"])
        self.assertNotIn("private account", str(rejected))

    def test_revocation_rejects_followup_after_an_authenticated_call(self):
        self.assertEqual(self.rpc("tools/list").status_code, 200)
        self.assertTrue(self.tokens.revoke(self.shared_grant["id"]))
        rejected = self.rpc("tools/list")
        self.assertEqual(rejected.status_code, 401)
        self.assertEqual(rejected.headers["www-authenticate"], 'Bearer realm="Brain"')
        self.assertEqual(self.rpc("tools/list", grant=self.private_grant).status_code, 200)

    def test_expected_network_authority_and_request_bounds(self):
        from brain.server import MAX_REQUEST_BYTES

        self.assertNotEqual(
            self.rpc("tools/list", extra_headers={"Origin": "https://another.example.test"}).status_code,
            200,
        )
        self.assertNotEqual(
            self.rpc("tools/list", extra_headers={"Host": "not-brain.example.test"}).status_code,
            200,
        )
        self.assertEqual(
            self.client.post("/mcp?mode=readonly", headers=self.headers()).status_code,
            400,
        )
        too_large = self.client.post(
            "/mcp",
            headers={**self.headers(), "Content-Type": "application/json"},
            content=b" " * (MAX_REQUEST_BYTES + 1),
        )
        self.assertEqual(too_large.status_code, 413)
