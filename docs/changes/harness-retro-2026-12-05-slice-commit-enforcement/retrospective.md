# Slice commit enforcement

US-1 recorded Update State after a successful lifecycle check, then recorded Clean Exit with a handoff document. Neither app repository received the required slice commit. The stage recorder checked command success and artifact presence without checking the commit outcome.

Classification is WORKFLOW_GAP. A slice can finish Update State or Clean Exit only after each affected app repository and the common repository have a recorded descendant commit containing the explicitly selected files, with those paths clean in the working tree.

`harness/scripts/commit-slice.py` accepts a workspace, slice ID, repository, message, and repeated `--path` arguments naming individual reviewed files. It commits those paths using Git's `--only` option and writes full baseline and resulting commit IDs under `evidence/commits/<slice>.json`. Existing unrelated staged changes stay staged. Each repository is committed separately. If a later repository fails, earlier commits and their records remain available for the retry.

The shared stage recorder validates these records before accepting Update State or Clean Exit. The completion checker used by the existing hooks also validates them, including receipts written outside the recorder. A missing repository commit, invalid baseline, or uncommitted edit rejects completion. A later slice may update the same file in a descendant commit; requiring the current file tree to remain byte-identical to the earlier slice commit incorrectly rejects normal multi-slice work.

The regression test creates three temporary repositories. It proves rejection of missing records and missing platform commits, acceptance after all three commits, preservation of unrelated staged files, acceptance when a later slice commits another version of the same path, and rejection of an uncommitted edit. `python3 harness/scripts/tests/slice-commit-contract-test.py` passed.

Existing completed slices without commit records now fail completion validation. Their source and test changes must be reviewed and committed through the command. Historical receipts are preserved. This change does not retroactively commit the mixed US-1, US-2, and rendering-fix working trees.

Review scope still depends on the explicit file list supplied to the command. Files containing changes for multiple slices require manual separation before using it. The instruction workflow still documents the direct Git command. Updating it to link this command requires approval of `.agents/workflows/sliced-lane-generator.md` under the repository's instruction-file policy.
