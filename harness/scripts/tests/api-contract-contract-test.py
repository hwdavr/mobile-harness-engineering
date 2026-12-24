#!/usr/bin/env python3
"""check-api-contract.py fails when an app's real client code stops matching sharedContracts/openapi.yaml.

Each broken-client case copies a frozen fixture client (tests/fixtures/api-contract/<platform>), breaks one
thing, and expects the matching finding; the fixture's call count pins the readers' completeness. The
shipped clients are only checked to match the contract, so adding an app call never breaks this test.
Invariant: a contradiction is a MISMATCH, code the readers cannot follow is UNRESOLVED, and both fail the
check; a reader that finds fewer calls in the frozen client fails here.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

COMMON = Path(os.path.abspath(__file__)).parents[3].resolve()
SCRIPT = COMMON / "harness/scripts/check-api-contract.py"
CONTRACT = COMMON / "sharedContracts/openapi.yaml"
FIXTURES = Path(os.path.abspath(__file__)).parent / "fixtures/api-contract"
FIXTURE_CALLS = "9 call(s)"  # every HTTP call in each frozen fixture client
SOURCE = {"android": "app/src/main/java", "ios": "NotesTakingAppiOS"}
CLIENT = {"android": "app/src/main/java/com/example/notesapp/data/notes/remote/NotesService.kt",
          "ios": "NotesTakingAppiOS/Data/Notes/NotesService.swift"}
sys.path.insert(0, str(COMMON / "harness/scripts/lib"))
import openapi_contract as oc  # noqa: E402

# (platform, name, text in the client, replacement, expected finding)
BROKEN_CLIENTS = [
    ("android", "unknown path", '@POST("v1/folders")', '@POST("v1/folder")', "MISMATCH POST /v1/folder "),
    ("android", "wrong method", '@PATCH("v1/items/{itemID}/move")', '@POST("v1/items/{itemID}/move")', "the contract only has PATCH"),
    ("android", "unknown query parameter", '@Query("includeDeleted")', '@Query("withDeleted")', "?withDeleted: query parameter not in the contract"),
    ("android", "renamed response field", "val sortKey: String? = null,", "val sortOrder: String? = null,", "NoteItemDto.sortOrder: not in the contract"),
    ("android", "wrong response type", "val version: Long? = null", "val version: String? = null", "NoteItemDto.version: the app uses string, the contract has integer"),
    ("android", "missing required request field", "DeleteItemRequestDto(val deviceId: String, val lastSyncedVersion: Long)",
     "DeleteItemRequestDto(val deviceId: String)", "never sends 'lastSyncedVersion'"),
    ("android", "undecodable null", "val deletedAt: String? = null", "val deletedAt: String", "NoteItemDto.deletedAt: the contract may return null"),
    ("android", "missing body", "        @Path(\"itemID\") itemId: String,\n        @Body request: DeleteItemRequestDto\n",
     "        @Path(\"itemID\") itemId: String\n", "sends no body, but the contract requires one"),
    ("android", "wrong response shape", "includeDeleted: Boolean = true\n    ): List<NoteItemDto>", "includeDeleted: Boolean = true\n    ): NoteItemDto",
     "the app uses NoteItemDto, the contract has array"),
    ("android", "path from a constant", '@POST("v1/notes")', "@POST(NOTES_PATH)", "UNRESOLVED "),
    ("android", "unreadable field type", "val isShared: Boolean? = null", "val isShared: Flag? = null", "has a field this check cannot read"),
    ("ios", "unknown path", '"/v1/folders" : "/v1/notes"', '"/v1/folder" : "/v1/notes"', "MISMATCH POST /v1/folder "),
    ("ios", "unknown suffix in one switch case", 'suffix = "/rename"', 'suffix = "/title"', "MISMATCH PATCH /v1/items/{itemID}/title "),
    ("ios", "wrong method in one switch case", 'method = "DELETE"', 'method = "PUT"', "MISMATCH PUT /v1/items/{itemID} "),
    ("ios", "wrong body in one switch case", "body = MoveItemRequestDTO(parentId: parentId,", "body = RenameItemRequestDTO(name: parentId,",
     "/move (NotesTakingAppiOS/Data/Notes/NotesService.swift:211) request RenameItemRequestDTO.name: not in the contract"),
    ("ios", "unknown query parameter", 'name: "includeDeleted"', 'name: "withDeleted"', "?withDeleted: query parameter not in the contract"),
    ("ios", "renamed response field", "var sortKey: String?", "var sortOrder: String?", "NoteItemDTO.sortOrder: not in the contract"),
    ("ios", "wrong response type", "var version: Int64?", "var version: String?", "NoteItemDTO.version: the app uses string, the contract has integer"),
    ("ios", "undecodable null", "    let deletedAt: String?\n", "    let deletedAt: String\n", "NoteItemDTO.deletedAt: the contract may return null"),
    ("ios", "renamed coding key", "enum CodingKeys: String, CodingKey { case parentId, deviceId, lastSyncedVersion }",
     'enum CodingKeys: String, CodingKey { case parentId, deviceId, lastSyncedVersion = "version" }', "never sends 'lastSyncedVersion'"),
    ("ios", "path the reader cannot follow", 'path: "/v1/items", method: "GET"', 'path: Self.itemsPath, method: "GET"', "cannot read the path"),
    ("ios", "request outside makeRequest", "    func listNotes(", "    func ping(url: URL) { _ = URLRequest(url: url) }\n\n    func listNotes(",
     "a request outside makeRequest"),
]


class ApiContract(unittest.TestCase):
    def run_check(self, platform, edits=(), contract=CONTRACT, shipped=False):
        """Run the check on a copy of the frozen fixture client, or of the shipped app source."""
        with tempfile.TemporaryDirectory(prefix="api-contract.") as folder:
            root = Path(folder)
            source = (COMMON / platform if shipped else FIXTURES / platform) / SOURCE[platform]
            shutil.copytree(source, root / SOURCE[platform])
            client = root / CLIENT[platform]
            for old, new in edits:
                text = client.read_text()
                self.assertEqual(text.count(old), 1, f"the fixture text must occur once: {old}")
                client.write_text(text.replace(old, new))
            return subprocess.run([sys.executable, str(SCRIPT), "--platform", platform, "--app-root", str(root), "--contract", str(contract)],
                                  capture_output=True, text=True)

    def test_the_shipped_clients_match_the_contract(self):
        for platform in ("android", "ios"):
            with self.subTest(platform=platform):
                result = self.run_check(platform, shipped=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("0 mismatch(es), 0 unresolved", result.stdout)

    def test_the_readers_find_every_call_in_the_frozen_clients(self):
        for platform in ("android", "ios"):
            with self.subTest(platform=platform):
                result = self.run_check(platform)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(FIXTURE_CALLS, result.stdout)

    def test_each_broken_client_fails_for_its_own_reason(self):
        for platform, name, old, new, expected in BROKEN_CLIENTS:
            with self.subTest(platform=platform, name=name):
                result = self.run_check(platform, [(old, new)])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(expected, result.stdout)

    def test_a_value_dependent_difference_is_a_risk_not_a_failure(self):
        result = self.run_check("android", [("    val content: String,\n    val sortKey: String,", "    val content: String?,\n    val sortKey: String,")])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("CreateNoteRequestDto.content: required by the contract, but left out when it is null", result.stdout)

    def test_a_contract_change_the_app_does_not_follow_fails(self):
        with tempfile.TemporaryDirectory(prefix="api-contract.") as folder:
            changed = Path(folder) / "openapi.yaml"
            text = CONTRACT.read_text()
            old = "    DeleteItemRequest:\n      type: object\n      required:\n"
            self.assertEqual(text.count(old), 1)
            changed.write_text(text.replace(old, old + "        - reason\n"))
            for platform in ("android", "ios"):
                with self.subTest(platform=platform):
                    result = self.run_check(platform, contract=changed)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("never sends 'reason'", result.stdout)

    def test_an_unreadable_contract_or_an_app_without_calls_never_passes(self):
        result = self.run_check("android", contract=Path("/nonexistent/openapi.yaml"))
        self.assertEqual(result.returncode, 2)
        with tempfile.TemporaryDirectory(prefix="api-contract.") as folder:
            (Path(folder) / SOURCE["ios"]).mkdir()
            empty = subprocess.run([sys.executable, str(SCRIPT), "--platform", "ios", "--app-root", folder], capture_output=True, text=True)
        self.assertEqual(empty.returncode, 1)
        self.assertIn("no API calls found", empty.stdout)

    def test_the_yaml_reader_reads_its_subset_and_rejects_the_rest(self):
        text = 'a: {}\n'.replace("{}", "[x, \"null\"]") + '"200":\n  - $ref: "#/b"  # note\n  - name: n\n    v: 1\nlist:\n- true\ntext: |\n  one: 1\n  two\nlast: ok\n'
        self.assertEqual(oc.parse_yaml(text), {"a": ["x", "null"], "200": [{"$ref": "#/b"}, {"name": "n", "v": 1}],
                                              "list": [True], "text": "one: 1\ntwo", "last": "ok"})
        for bad in ("a: {b: 1}\n", "a: &x 1\n", "a: *x\n", "a: one\n  two\n", "a:\n\tb: 1\n", "a: 1\na: 2\n", "a: [1,\n  2]\n", "just text\n"):
            with self.subTest(yaml=bad), self.assertRaises(oc.ContractError):
                oc.parse_yaml(bad)


if __name__ == "__main__":
    unittest.main()
