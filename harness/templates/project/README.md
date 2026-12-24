# {{PRODUCT}}

Android and iOS app built with a harness for AI coding agents. Agents start at [AGENTS.md](AGENTS.md).

## Finish the setup

1. **Add the apps.** Put each app's code in `android/` and `ios/`, commit each folder in its own repository, and add
   both here as submodules named `android` and `ios`. Their harness files are links into `harness-core`, so they work
   only inside this project.
2. **Check the app facts** in `android/harness/app.json` and `ios/harness/app.json`: package, Xcode target, simulator,
   routes, and the paths each feature owns.
3. **Tune the platform rules** in each app's `.agents/rules/` to your architecture.
4. **Define the product.** Ask your agent to explore the product (`product-explore`). It fills
   `docs/product/product.md` and records your approval; `check-feature-lifecycle.sh` fails until then.
5. **Fill in the design system** under `UX/design-system/` and choose the design tool in `UX/design-tool.json`.
6. **Add secrets** to the untracked `android/local.properties` and `ios/Config/Secrets.xcconfig`.

## Update the harness

`harness/`, `.agents/` and the apps' harness scripts are links into the `harness-core` submodule, which other projects
share. Fix the harness there, in its own branch and pull request. To take a newer version, run
`git submodule update --remote harness-core`, run the checks below, and commit the new submodule version.

## Verify


```sh
bash harness/scripts/check-feature-lifecycle.sh
bash harness/scripts/tests/run-platform-gate-tests.sh
```
