"""Protect the user-selected editor scope without losing catalog history."""

import unittest

from parity.inventory import EDITOR_UPDATE, RED, breakdown, editor_names, rows, scope


class ParityScopeTest(unittest.TestCase):
    def test_legacy_ownership_is_separate_from_editor_use(self):
        self.assertEqual(scope("cli-RootCommand/husk", "src/cli.rs"), "legacy-husk")
        self.assertEqual(scope("cli-CrateCommand/husk crate inspect", "crates/husk-cli/src/lib.rs"), "legacy-husk")
        self.assertEqual(scope("tests-crates/crates/husk-lsp/src/lib.rs:1/lookup", "crates/"), "legacy-husk")
        self.assertEqual(scope("tests-src/src/plugin/registry.rs:1/executes_husk_command", "src/"), "legacy-husk")
        for feature in (
            "cli-RootCommand/plugin",
            "tests-src/src/plugin/package.rs:1/language_only_package_installs_without_husk_or_native_companion",
            "tests-src/src/plugin/runtime.rs:1/neotree_search_virtualizes_deep_results_without_husk_rendering",
            "tests-src/src/highlighter.rs:1/markdown_fenced_husk_boundaries_and_custom_definitions_reparse",
            "tests-crates/crates/red-filetype/src/lib.rs:1/detect_husk",
        ):
            with self.subTest(feature=feature):
                self.assertEqual(scope(feature, "src/"), "editor")

    def test_scoping_preserves_evidence_and_keeps_new_items_open(self):
        catalog = {"red": RED, "groups": {"cli-RootCommand": dict(
            source="src/cli.rs", items=["husk", "plugin", "future"], mode="CLI",
            owner="main.k1", expected="Check arguments",
        )}}
        evidence = {"cli-RootCommand/husk": {"red": RED, "status": "partial", "note": "Historical comparison"}}
        report = list(rows(catalog, evidence))
        self.assertEqual([row["scope"] for row in report], ["legacy-husk", "editor", "editor"])
        self.assertEqual([row["status"] for row in report], ["partial", "unverified", "unverified"])
        self.assertEqual(report[0]["note"], "Historical comparison")
        self.assertEqual({row["target"] for row in report}, {RED})

    def test_breakdown_counts_each_in_scope_item_once(self):
        groups = {
            "cli-RootCommand": ["husk", "update"],
            "keys-vim-normal": ["x", "h"],
            "keys-helix-normal": ["x"],
            "tests-src": ["src/ui.rs:9/renders", "src/ui.rs:32/renders"],
            "revide": ["x86_64-apple-darwin"],
            "future": ["example"],
        }
        catalog = {"red": RED, "groups": {
            group: dict(source="src/ui.rs", mode="all", owner="tests/", expected="Replay", items=names)
            for group, names in groups.items()
        }}
        evidence = {
            "keys-vim-normal/*": dict(red=RED, status="partial", note="Checked a subset"),
            "keys-vim-normal/h": dict(red=RED, status="missing", note="Separate result"),
            "revide/x86_64-apple-darwin": dict(red=RED, status="blocked", note="Needs hardware"),
        }
        areas = breakdown(rows(catalog, evidence))
        self.assertEqual(areas["Command line"], {"unverified": 1})
        self.assertEqual(areas["Rust tests"], {"unverified": 2})
        self.assertEqual(areas["Vim bindings"], {"partial": 1, "missing": 1})
        self.assertEqual(areas["Helix bindings"], {"unverified": 1})
        self.assertEqual(areas["Desktop builds"], {"blocked": 1})
        self.assertEqual(areas["future"], {"unverified": 1})
        self.assertEqual(sum(group.total() for group in areas.values()), 8)

    def test_same_name_is_not_evidence_for_a_different_editor_revision(self):
        catalog = {"red": EDITOR_UPDATE, "groups": {"action": dict(
            source="src/action.rs", items=["FormatSelection", "FormatTextRange"],
            mode="all", owner="modal/format-text.k1", expected="Compare selection",
        )}}
        for identifier in ("action/FormatSelection", "action/*"):
            for old in (RED, None):
                with self.subTest(identifier=identifier, old=old), self.assertRaisesRegex(
                    ValueError, "does not target Red"
                ):
                    list(rows(catalog, {identifier: {"status": "partial", "red": old, "note": "Older run"}}))
        current = {"action/FormatSelection": {"status": "partial", "red": EDITOR_UPDATE, "note": "Current run"}}
        result = list(rows(catalog, current))
        self.assertEqual([r["status"] for r in result], ["partial", "unverified"])
        self.assertEqual(result[0]["tested_red"], EDITOR_UPDATE)

    def test_moved_tests_keep_distinct_ids_but_compare_by_name_with_multiplicity(self):
        def catalog(revision, first):
            return {"red": revision, "groups": {"tests-src": dict(
                source="src/", mode="reference", owner="tests/", expected="Replay",
                items=[f"src/ui.rs:{first}/renders", "src/ui.rs:90/renders",
                       "src/plugin/registry.rs:1/executes_husk_command"],
            )}}

        before = catalog(RED, 30)
        after = catalog(EDITOR_UPDATE, 42)
        self.assertEqual(editor_names(before), editor_names(after))
        self.assertEqual(editor_names(after), {"tests-src/src/ui.rs/renders": 2})
        report = list(rows(after, {}))
        self.assertEqual(report[0]["id"], "tests-src/src/ui.rs:42/renders")
        self.assertEqual(report[0]["target"], EDITOR_UPDATE)
        self.assertEqual(report[0]["status"], "unverified")
