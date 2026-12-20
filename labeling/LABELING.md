# Blind precision labeling

This directory measures precision (how many flagged items are real) for every tool in the benchmark, using a
mechanically drawn sample of findings from the unseen-repo cohort. Recall comes from the post-release CVE and
cleanup-PR tracks and is scored elsewhere.

The Skylos author maintains this benchmark and also adjudicates AI disagreements. The design therefore makes every
human decision visible, and it always reports a second precision figure, the AI-unanimous view, that contains no
human input at all.

## Pipeline

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1. Sample | `make_packet.py` | `run_results.json`, `manifest.json` | `packet.jsonl` (public), `key.json` (sealed), `commitment.json` (public) |
| 2. Evidence | `build_evidence.py` | `packet.jsonl`, fresh clones | `evidence/<item_id>.txt`, `evidence/index.json` |
| 3. Label | `ai_labeler.py` (run twice, two vendors) | `packet.jsonl`, `evidence/`, this file, one provider config | `labels-<name>.jsonl` |
| 4. Merge | `merge_labels.py` | both label files, `packet.jsonl`, optional `adjudications.jsonl` | `final_labels.jsonl`, `adjudication_queue.jsonl`, `merge_summary.json` |
| 5. Score | `score_precision.py` | `key.json`, `final_labels.jsonl`, both label files | `precision.json`, `precision.md` |

```bash
python3 labeling/make_packet.py --run-results results/run_results.json --manifest results/manifest.json \
  --out-dir results/labeling [--per-tool 25] [--seed <text>]
python3 labeling/build_evidence.py --packet results/labeling/packet.jsonl --out-dir results/labeling/evidence
python3 labeling/ai_labeler.py --packet packet.jsonl --evidence-dir evidence --rubric labeling/LABELING.md \
  --config labeling/configs/anthropic.example.json --out-dir labels [--limit N]
python3 labeling/merge_labels.py labels/labels-A.jsonl labels/labels-B.jsonl --packet packet.jsonl \
  [--adjudications adjudications.jsonl] --out-dir merged
python3 labeling/score_precision.py --key results/labeling/key.json --final merged/final_labels.jsonl \
  --labels-a labels/labels-A.jsonl --labels-b labels/labels-B.jsonl --out-json precision.json --out-md precision.md
```

### Sampling

- Only cohort cases (track `unseen_repo_cohort`, checkout `ok`, scanner run status `ok`) are used.
- A stratum is one (category, language, scanner). Each tool's findings in a stratum are first collapsed to distinct
  claims. A dead-code claim is (repo, commit, file, line, normalized symbol). A security claim is (repo, commit,
  file, line, family), where the family comes from `cwe_matching.finding_cwe_families`. A finding with several
  families gets one combined family such as `weak_crypto+weak_hash`. A finding with none gets `unspecified`.
- `deterministic_sample` draws `--per-tool` claims per stratum from the sorted pool, seeded with
  `<seed>:<category>:<language>:<scanner>`. The default seed is the run's `manifest_sha256`. The manifest is fixed
  before any scanner runs, so nobody can choose the seed after seeing findings.
- Claims drawn by several strata are merged into one packet item, so a location is labeled once. The item id is
  `sha256(seed + "\n" + [category, repo, commit, file, line, symbol_or_family])[:12]`, and the packet is ordered by
  item id.
- A tool's precision uses only the items drawn in that tool's own stratum. If another tool's stratum pulled in an
  item that this tool also flagged, the item does not count for this tool, because that would make its sample
  non-uniform. The key records every tool that flagged each item and the strata that drew it.
- Findings whose path is absolute or escapes the repository cannot be labeled. They are counted per stratum and left
  out of the pool.

### Blindness and commitment

- The packet has only: item id, category, language, repo, commit, file, line, normalized kind or family, symbol, a
  neutral claim sentence and a GitHub permalink. It never has a scanner name, rule id, scanner message or severity.
  `make_packet.py` refuses to write a packet whose generated text names a tool or one of the run's rule ids.
- Publish `commitment.json`, which holds the packet and key sha256, before labeling starts. Keep `key.json` sealed
  until both AI label files and the adjudication file are final. Anyone can rerun `make_packet.py` on the published
  run and get identical packet and key hashes.
- Each AI labeler runs as its own job with only the packet, the evidence directory, this file and its provider
  config. It has no checkout of results, no `key.json`, no `run_results.json`, no raw scanner output and no other
  labeler's file. The two labelers come from different model vendors. `ai_labeler.py` has no option for any other
  input and refuses inputs that are, or look like, sealed files or another labeler's output.
- Every label records provider, vendor, requested and served model, the sha256 of the prompt for each attempt, the
  rubric and system prompt hashes, the evidence hash, temperature, effort, a timestamp and the raw responses. Publish
  these files with the prompts (`ai_labeler.build_system_prompt`), the evidence and this rubric.

### Views

- **AI-unanimous view.** An item counts only when both AI labelers gave the same label and that label is not
  `unsure`. Every other item is `unresolved` and left out of the precision for that view. No human input is used.
- **With-adjudication view.** The AI-unanimous items plus the human label for each item in the disagreement queue.
  Queue items without an adjudication stay `unresolved`.
- Dead code: `dead` is a true positive and `alive` a false positive. `test_only` and `unsure` are excluded and
  counted. Security: `true_positive` and `false_positive` count. `unsure` is excluded and counted.
- Precision is TP / (TP + FP) per stratum, with a 95% Wilson score interval. Cohen's kappa between the two AI
  labelers is reported per category and per (category, language), alongside raw agreement and coverage counts.

### Adjudication rules

- The adjudicator sees only `adjudication_queue.jsonl`: the item, the evidence and the two AI opinions in a per-item
  shuffled order with no labeler names. It never shows tool identity.
- `adjudications.jsonl` has one line per decision: `{"item_id": ..., "label": ..., "note": ...}` and optionally
  `adjudicator`. A note is required. `merge_labels.py` rejects decisions on items that are not in the queue, so a
  human cannot override an AI-unanimous label.
- The adjudication file is locked by hash and kept unchanged; the maintainer shares it on request. `precision.md` lists for every tool how many of its sampled items
  were decided by a human and which way, next to the AI-unanimous figure, so a reader can see whether adjudication
  moved any tool's result.
- Adjudicate with the same rubric below and the same evidence file. Judge the claim, not the tool.

### Three AI labelers and a judge

A round whose plan says so adds a third labeler from a third company and a judge.

- `merge_labels.py` takes a third label file. An item is final only when all three give the same label that is not `unsure`.
- `judge.py` decides every other item with a fresh Claude session per item, without tools or notes. It sees the rubric, the evidence and the three
  opinions in a per-item shuffled order without names. Its reasons go to `adjudications.jsonl` and the full record to `judge-log.jsonl`.
- The judge can answer `unsure`. Such an item stays open and is not counted.
- A round with an `amendment.json` may settle an item on two `alive` labels (`merge_labels.py --two-alive`). Any other item still needs all
  three. `ai_labeler.py --only` takes the list of items an AI still has to label.
- The score with only the items all three agree on is always shown next to it, so a reader can see what the judge changed.

### One AI labeler

When only one AI labeler is available, run `ai_labeler.py` once and pass only its file to `merge_labels.py` and
`score_precision.py` (no `labels_b`, no `--labels-b`).

- Its labels other than `unsure` are final (provenance `single_ai`). Its `unsure` and invalid answers go to
  `adjudication_queue.jsonl` with its opinion, and are decided as above.
- `merge_labels.py` writes `audit_queue.jsonl`: per (category, language), the `--audit-per-group` items (default 5)
  with a final AI label whose `sha256(packet_sha256 + ":audit:" + item_id)` sorts first. The queue has the claim and
  allowed labels only, never the AI label. The maintainer labels each one in `audits.jsonl` (`item_id`, `label`,
  optional `note`). Audit labels are recorded next to the AI label and never replace it.
- `review_server.py` serves both queues on 127.0.0.1. It shows the AI label for an audit item only after the audit
  label is saved, and a saved audit label cannot be changed.
- `precision.md` reports AI-only precision, precision with the decisions, and the audit agreement with Cohen's
  kappa per category and language. The workflow stage `finalize-single` checks the commit order and hashes
  described in `METHODOLOGY.md` before it scores.

### Known limits

- Some identity signals remain. Kind vocabularies, line conventions and symbol formats differ between tools; for
  example only some tools report `export` or `type` items. When several tools flag the same location, the item kind
  follows a fixed kind order, not a tool order.
- Evidence is bounded at about 24 KB for dead code and 40 KB for security. The symbol search is textual and can match unrelated identifiers with the same
  name. Enclosing functions outside Python are found with a brace heuristic.
- Credential-shaped values in evidence are masked to their first four characters plus a length, so published
  evidence never copies a live key. Labelers judge secrets from the variable, the context and that shape.

<!-- labeler-rubric:start -->
## Rubric

You receive one claim about one location in a repository at a fixed commit, plus bounded evidence: a code window
around the line, and for dead code the other occurrences of the symbol and package hints, or for security the
enclosing function, the code that calls it and the start of the file. Decide whether the claim is correct. You are not told which tool made the claim. Use only the
evidence, plus general knowledge of the language, its standard library and common frameworks. Lines marked `>>` are
the reported line.

Choose `unsure` when the evidence does not settle the question. Do not guess. A confident wrong label is worse than
`unsure`.

### Dead-code claims

A dead-code claim says a code element is never used and can be removed.

- `dead`: no live code uses it, and removing it would not change the behaviour of the program, its published API or
  its tests' view of production code. For a variable, the value is never read. For an import, the name is never
  used and the import has no needed side effect and is not a re-export. For a parameter, no caller passes it by
  name and no signature contract requires it. For a file, nothing imports, loads, bundles or executes it.
- `alive`: the element is used, or must stay. That includes:
  - a reference from non-test code, including scripts, CLIs, build and config files, templates and other packages
    in the same repository;
  - framework registration: decorators such as routes, CLI commands, signal handlers, pytest fixtures and hooks,
    Celery tasks, ORM fields and models, plugin and entry-point registration, React or Vue components used in
    templates, Go `init` and `main`, and methods called by a framework or protocol such as `__enter__`, `ServeHTTP`
    or lifecycle hooks;
  - dynamic or string access: `getattr`, `importlib`, reflection, registries keyed by name, string-based routing or
    dispatch tables that can reach this name;
  - entry points: console scripts, `bin` fields, `main` and `exports` in package metadata, files run directly;
  - public API of a published library: an exported name of a package meant for other projects. Signs: packaging
    metadata with a project name and no private flag, an `__all__` that lists it, a package `__init__` that
    re-exports it, `main`/`exports`/`types` fields in package.json, or a Go exported identifier in a non-`main`,
    non-`internal` package. Code inside an application (not a library) does not get this exemption;
  - a parameter required by an interface, override, callback or framework signature;
  - code defined in a test file and used by tests, including test functions and fixtures collected by the test
    framework.
- `test_only`: the element lives in non-test code and its only uses are in test paths, with no other reason to be
  alive.
- `unsure`: the evidence cannot settle it. Typical cases: a very common name whose matches cannot be told apart from
  this definition, dynamic access that might reach it, or a cut-off evidence file that hides the deciding code.

A reference from code that is itself clearly dead does not make an element alive, but only if the evidence shows that
the referring code is dead. A comment or documentation mention is not a use. Occurrence lines are textual matches:
check that each one refers to this definition and not to another object with the same name.

### Security claims

A security claim names a weakness family at a line, or says `unspecified`.

- `true_positive`: the code at that line, or the statement that spans it, is a real instance of the named weakness.
  - Injection, traversal, SSRF, XSS, redirect, template and deserialization families need data that someone outside
    the program's trust boundary can influence (request data, uploaded or downloaded content, messages from other
    services or tenants) to reach the operation without adequate validation, escaping or parameterization. A value
    supplied by the operator of a local developer tool is not attacker data unless the tool is meant to process
    untrusted input.
  - Weak hash, weak crypto and weak random need a security purpose: passwords, tokens, session or reset IDs,
    signatures, keys, integrity against an attacker.
  - TLS verification needs real network traffic outside tests with verification turned off or broken.
  - Hard-coded secret needs a value that looks like a real credential, not a placeholder, example, empty string,
    test dummy or a public identifier. A real-looking credential counts even in a test file.
  - Auth claims need a reachable path that skips or weakens an authentication or authorization check.
- `false_positive`: the weakness is not real at that line. Examples: constant or validated input, a safe API form,
  a non-security use, test-only code (except real secrets), dead or unreachable code, or the dangerous operation is
  not at that line.
- The claim must be correct in kind. If the line has a real weakness of a different family than the one claimed,
  label `false_positive`. A combined family such as `weak_crypto+weak_hash` is correct when any listed family is
  real.
- An `unspecified` claim is `true_positive` if any real security weakness is at that line, judged by the same
  standards.
- `unsure`: the source of the data or the purpose cannot be determined from the evidence, for example a function
  parameter whose callers are not shown and whose role is unclear.

### Worked examples

Dead code:

1. `def _legacy_format(row)` in `app/utils.py`; the occurrence search finds no match outside its definition; no
   `__all__`, no packaging entry. Label `dead`.
2. `def index()` under `@app.route("/")` with zero occurrences. The decorator registers it with the framework. Label
   `alive`.
3. `def parse_header(raw)` in `pkg/parser.py`; the only occurrences are `[test] tests/test_parser.py` lines. Label
   `test_only`.
4. `from .client import Client` in `src/pkg/__init__.py`; `pyproject.toml` has `[project] name = "pkg"` and
   `__all__` lists `Client`. Re-exported public API of a published package. Label `alive`.
5. Go `func NewClient(...)` in `client/client.go`, package `client`, module path declared in `go.mod`, path has no
   `internal/` segment, no in-repo callers. Exported library API. Label `alive`. The same function in
   `package main` with no callers would be `dead`.
6. `def handle_get(self)` with no direct calls, but the class calls `getattr(self, "handle_" + method.lower())`.
   Label `alive`.
7. `def run(self)` with 40 occurrences of `run`, all of them `.run(` on unrelated objects whose types the evidence
   does not show. Label `unsure`.
8. Parameter `request` of a function registered as a view callback whose signature the framework fixes. Label
   `alive`.

Security:

1. Claim SQL injection; line is `cursor.execute(f"SELECT * FROM users WHERE id = {request.args['id']}")`. Label
   `true_positive`.
2. Claim SQL injection; line is `cursor.execute(f"SELECT * FROM {TABLE}")` and `TABLE` is a module constant. Label
   `false_positive`.
3. Claim OS command injection; `subprocess.run(cmd, shell=True)` where `cmd` is built only from string literals.
   Label `false_positive`.
4. Claim weak hash; `hashlib.md5(body).hexdigest()` used as a cache key. Label `false_positive`. The same call
   hashing a password before storage is `true_positive`.
5. Claim path traversal; the line builds a SQL string from request data and touches no file. The real weakness is
   SQL injection, not the claimed family. Label `false_positive`.
6. Claim `unspecified`; the line is `yaml.load(uploaded_file.read())` with no safe loader. Label `true_positive`.
7. Claim TLS verification; `requests.get(url, verify=False)` in the production HTTP client. Label `true_positive`.
8. Claim hard-coded secret; `password = "changeme"` in a test fixture. Label `false_positive`. A 40-character
   random-looking token assigned to a cloud secret-key variable in application config is `true_positive`; in
   evidence it appears masked, for example `"AKIA...[16 chars masked]"`.

### Answer format

Give one label, a confidence from 0 to 1, a reason of at most 60 words, and the evidence lines you relied on as
`path:line` or `path:start-end`.
<!-- labeler-rubric:end -->
