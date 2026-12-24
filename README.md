# Mobile harness

Shared harness for AI coding agents that build Android and iOS apps: rules, skills, workflows, checks, hooks and
templates. Projects use it as a Git submodule named `harness-core` and keep their own product docs, designs, change
workspaces and apps.

## Start a new project

```sh
python3 harness/scripts/init-project.py --output ../acme-tasks --name "Acme Tasks" \
  --android-package com.acme.tasks --ios-target AcmeTasks
```

Then follow **Finish the setup** in the new project's `README.md`.

## Add it to an existing project

```sh
git submodule add <this repository's URL> harness-core
python3 harness-core/harness/scripts/link-project.py
```

The second command links `harness/`, `.agents/` and the apps' harness scripts to the submodule. It never replaces real
files: if some are in the way, it lists them and changes nothing.

## Layout

| Path | Contents |
|---|---|
| `harness/`, `.agents/` | Common scripts, templates, rules, skills and workflows |
| `platforms/android/`, `platforms/ios/` | Platform rules, skills and checks, linked into each app |
| `platforms/*/harness/app.json` | Example values only; each app keeps its own `harness/app.json` |

## Change the harness

Work on a branch here and open a pull request. Each project stays on its recorded version until it moves its submodule
to a newer one. Keep project names, routes and product rules out of this repository.

Scripts find the project through the links, so run them from the project (`bash harness/scripts/...`), not from
`harness-core/`.
