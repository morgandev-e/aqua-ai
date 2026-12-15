# Aqua Core Architecture 07 — 2026-12-14

Continues Core Engineering 06 in place. 62 registered operations, 161 original
educational notes (75 finance), 12 departments, and 635 preserved catalog
reference listings. No catalog entry is represented as active merely because
it is listed.

## Working project review

- Explicit `project-review:` command and JSON attachment integration, with
  local-only capability routing. Help includes a working manifest example.
- Strict manifest intake: 1–12 submitted Python files, 7,500 character total
  budget, full regular-package ancestry, no traversal paths, duplicate keys,
  conflicting package/module names, case collisions, or invalid source types.
  External declarations are optional and cannot collide with local roots.
  Files are named content, not paths for the runtime to access.
- Five registered steps: inventory, multi-file static scan, dependency
  extraction/analysis, integrity verification, report. The middle two have
  independent dependencies and can run in the existing two-worker scheduler.
- Source-level import records include a file index, physical source line,
  module/nested scope, target text, classification and local destination where
  applicable. Local explicit references and possible package submodule
  references yield directed edges. All other statuses are visible separately.
- Potential cyclic groups and transitive downstream impact per file, including
  the union for selected changed files. DFS and Boolean-matrix closure have
  separate implementations; both depend on the same bounded source model.
- Verified dependency evidence JSON download and a directed Canvas graph in
  Execution. The graph only draws edges recorded by the verified analysis.
  Full source-linked text report is available from Chat and Execution.
- Six original computing knowledge notes, with source pointers.

## Verification

70 automated unittest methods pass, including eight new project-review tests.
The supplied eight-file synthetic fixture includes a five-file potential
dependency cycle, conditional/deferred imports, relative package imports,
unclassified and declared external imports, an unresolved local target,
a syntax-invalid file and a line-level defect. The expected graph and affected
files are asserted, and the normal authenticated HTTP path works without
outbound requests. The test suite also checks manifest rejection, no submitted
execution, changed artifact rejection, capped findings, help, and 160 seeded
randomly generated import graphs against a separate repeated-path-composition
oracle. Prior 200 restricted Python oracle checks and finance tests remain.
See results/architecture07/tests.log.

Reference: Python 3.12 import system
https://docs.python.org/3.12/reference/import.html

## Limits and next steps

No model-weight training, paid calls, arbitrary source execution, package
installation, source edits or deployment. The static graph deliberately omits
dynamic imports, Python import hooks, runtime module availability and implicit
package initialization; possible submodules may instead be exported values.
The bounds target small explicit project manifests, not full repositories.
No new browser/device rendering verification; JavaScript syntax was checked.
Next checkpoint should use the source evidence and dependency information
to guide targeted engineering tests or project-specific diagnostic workflows.
