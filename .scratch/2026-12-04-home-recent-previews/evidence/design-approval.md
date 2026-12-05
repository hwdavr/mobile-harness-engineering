# Design approval

- Approved by: requesting user, 2026-12-04.
- Scope: current six-state candidate including the latest folder text inset.
- Candidate: `UX/NotesApp.home-fidelity-candidate.fig`
- Candidate SHA-256: `64b3e09eaeaa60f839ba77be20e2566d5bf43ad557a519710bba139a8bd14ac8`
- UI contract: `UI_contract.md`
- UI contract SHA-256 after recording approval: `3201c3e31da8cc3a8c61262bef7a5981580640aacba444732cb159a92c31a338`
- Promotion: pending; `design/folder-inset-check.log` records design lint FAIL (458 findings). The canonical source has not been changed.

- Superseded: subsequent 1 dp loading-group height adjustment changed the candidate; exact revised candidate requires approval.

- Revised exact candidate approved by requesting user on 2026-12-04: `808f5fe2f9c67a38593baeb7c35f40f79596581c7b98671f5153847d30209d7e`.
- Approved UI contract SHA-256: `d2310b05bf8ab7ec719799bcce5457ff8fbcc71c759074a044ca8a6070329ff2`.
- Promotion remains pending the failed design lint gate.

- Superseded: user authorized darkening navigation labels after the above approval. The revised exact candidate requires design approval.

- User approved the exact contrast-token candidate on 2026-12-04.
- Candidate SHA-256: `4426359e124d09818c9f71fb3c93da1e0be2bc4251b44a71de16070850847aa2`.
- Approved UI contract SHA-256: `4798599b1c52a5e2d36bc4bc2e5a0c12dab21571f2f48986e611eb18b987d9d6`.
- Promotion remains pending the failed design lint gate (`design/contrast-tokens-check.log`).

- On 2026-12-04 the user explicitly instructed: “Ignore the lint check continue.” This authorizes proceeding despite the recorded lint failure; it does not make the lint check pass or establish that all findings are false positives. `design/contrast-tokens-check.log` remains FAIL with 411 findings.

- The approved candidate was promoted to `UX/NotesApp.fig` on 2026-12-04. The promoted source has SHA-256 `4426359e124d09818c9f71fb3c93da1e0be2bc4251b44a71de16070850847aa2`; the pre-promotion source is retained at `design/pre-promotion-source.fig`.
- `design/promoted-check.log`: reopen, exports and reviewed diff pass; lint remains FAIL with 411 findings despite the user instruction to proceed. No lint pass is asserted.
