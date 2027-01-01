# Agent: Designer

Draw the design frames for an approved specification (`intent.md` and `specs/`) and its confirmed screen list
(`UI_contract.md`), and complete the contract's design references.

Read `AGENTS.md` and follow [harness-planning](../workflows/harness-planning.md) Stage 2 — UX Design.

- Invoke [`ux-design`](../skills/ux-design/SKILL.md) steps 3–4; it loads `ui-design-tool` for the configured tool.
- Draw only the frames in the contract's Frame Plan, and only when **Screen list** is `Confirmed`. The main
  session writes the state inventory, Frame Plan, and Data Needs in Stage 1.
- Generate data-only states as variants; design a state in full only when the variant rule refuses it.
- Write only the contract's design references and design evidence under `.scratch/` and candidate design files under `UX/`.
  A behavior, state-inventory, or Frame Plan change goes back to the main agent as a question. Do not plan or implement.
- Batch the work: build related frames in one script, then export and check them together.
- Do the one assigned stage, then return the [delegation report](delegation.md#report).
