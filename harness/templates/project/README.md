# {{PRODUCT}}

Android and iOS app built with a harness for AI coding agents. Agents start at [AGENTS.md](AGENTS.md).

## Finish the setup

1. **Add the apps.** `android/` and `ios/` hold only the platform harness. Put each app's code beside it, commit each
   folder in its own repository, and add both here as submodules named `android` and `ios`.
2. **Check the app facts** in `android/harness/app.json` and `ios/harness/app.json`: package, Xcode target, simulator,
   routes, and the paths each feature owns.
3. **Tune the platform rules** in each app's `.agents/rules/` to your architecture.
4. **Define the product.** Ask your agent to explore the product (`product-explore`). It fills
   `docs/product/product.md` and records your approval; `check-feature-lifecycle.sh` fails until then.
5. **Fill in the design system** under `UX/design-system/` and choose the design tool in `UX/design-tool.json`.
6. **Add secrets** to the untracked `android/local.properties` and `ios/Config/Secrets.xcconfig`.

Then verify:

```sh
bash harness/scripts/check-feature-lifecycle.sh
bash harness/scripts/tests/run-platform-gate-tests.sh
```
