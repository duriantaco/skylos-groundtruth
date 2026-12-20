from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from groundtruth.score import GROUP_OF_KIND, TOOL_GROUPS, LabeledRepo
from groundtruth.universe import definitions_for_language, packet_items, repo_definitions
from labeling.build_evidence import RepoIndex, render_item_evidence


class TestMultiLangUniverse(unittest.TestCase):
    def test_typescript_definitions_and_tsx(self) -> None:
        ts_src = (
            "import React, { useState as useS, type Foo } from 'react';\n"
            "import * as fs from 'node:fs';\n"
            "export interface User { id: string; }\n"
            "type Alias = number;\n"
            "enum Mode { Fast, Slow }\n"
            "export const arrowFn = (x: number) => x + 1;\n"
            "export function helper() { return arrowFn(1); }\n"
            "class Service {\n"
            "  constructor() {}\n"
            "  run() { return helper(); }\n"
            "}\n"
        )
        entries = definitions_for_language(ts_src, language="typescript", rel_path="src/app.tsx")
        by_sym = {(kind, sym) for _, kind, sym in entries}
        self.assertIn(("import", "React"), by_sym)
        self.assertIn(("import", "useS"), by_sym)
        self.assertIn(("import", "Foo"), by_sym)
        self.assertIn(("import", "fs"), by_sym)
        self.assertIn(("type", "User"), by_sym)
        self.assertIn(("type", "Alias"), by_sym)
        self.assertIn(("type", "Mode"), by_sym)
        self.assertIn(("function", "arrowFn"), by_sym)
        self.assertIn(("function", "helper"), by_sym)
        self.assertIn(("class", "Service"), by_sym)
        self.assertIn(("method", "run"), by_sym)
        self.assertNotIn(("method", "constructor"), by_sym)

    def test_go_definitions(self) -> None:
        go_src = (
            'package demo\n\n'
            'import (\n'
            '    "fmt"\n'
            '    _ "net/http/pprof"\n'
            '    mylog "github.com/org/logger/v2"\n'
            '    "github.com/org/client/v3"\n'
            ')\n\n'
            'type Server struct{}\n'
            'func NewServer() *Server { return &Server{} }\n'
            'func (s *Server) Start() { fmt.Println(mylog.Info, client.Version) }\n'
        )
        entries = definitions_for_language(go_src, language="go", rel_path="server.go")
        by_sym = {(kind, sym) for _, kind, sym in entries}
        self.assertIn(("import", "fmt"), by_sym)
        self.assertIn(("import", "mylog"), by_sym)
        self.assertIn(("import", "client"), by_sym)
        self.assertNotIn(("import", "_"), by_sym)
        self.assertIn(("type", "Server"), by_sym)
        self.assertIn(("function", "NewServer"), by_sym)
        self.assertIn(("method", "Start"), by_sym)

    def test_rust_definitions_and_evidence_hints(self) -> None:
        rs_src = (
            "use std::collections::{HashMap, self};\n"
            "use std::io::Read as IoRead;\n"
            "use std::fmt::*;\n\n"
            "pub struct Engine;\n"
            "enum State { Ready }\n"
            "trait Runner { fn exec(&self); }\n"
            "type Score = u64;\n"
            "impl Engine {\n"
            "    pub fn run(&self) {}\n"
            "}\n"
            "fn standalone_helper() {}\n"
        )
        entries = definitions_for_language(rs_src, language="rust", rel_path="src/lib.rs")
        by_sym = {(kind, sym) for _, kind, sym in entries}
        self.assertIn(("import", "HashMap"), by_sym)
        self.assertIn(("import", "collections"), by_sym)
        self.assertIn(("import", "IoRead"), by_sym)
        self.assertIn(("class", "Engine"), by_sym)
        self.assertIn(("class", "State"), by_sym)
        self.assertIn(("class", "Runner"), by_sym)
        self.assertIn(("type", "Score"), by_sym)
        self.assertIn(("method", "exec"), by_sym)
        self.assertIn(("method", "run"), by_sym)
        self.assertIn(("function", "standalone_helper"), by_sym)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Cargo.toml").write_text('[package]\nname = "demo"\n', encoding="utf-8")
            (root / "src").mkdir()
            (root / "src" / "lib.rs").write_text(rs_src, encoding="utf-8")
            found, unparsed = repo_definitions(root, language="rust")
            self.assertEqual(unparsed, [])
            items = packet_items("seed123", "org/demo", "a" * 40, found, language="rust")
            self.assertTrue(len(items) >= 10)
            idx = RepoIndex(root, "rust")
            ev, _ = render_item_evidence(idx, items[0])
            self.assertIn("Cargo.toml", ev)
            self.assertIn("src/lib.rs=yes", ev)

            # LabeledRepo handles type/export/class/function/method cleanly
            labeled = LabeledRepo(items)
            self.assertIn("knip", TOOL_GROUPS)
            self.assertIn("go_deadcode", TOOL_GROUPS)
            self.assertEqual(GROUP_OF_KIND["type"], "definition")
            self.assertEqual(GROUP_OF_KIND["export"], "definition")
            self.assertIsNotNone(labeled)


if __name__ == "__main__":
    unittest.main()
