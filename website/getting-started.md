---
title: Getting started with Mobile Harness Engineering
description: Install the shared mobile coding-agent harness, try the Android and iOS demo, or initialize a new project using a Git submodule.
---

# Getting started with Mobile Harness Engineering

Choose the demo to explore an existing working project, the initializer for a new project, or the submodule integration for an existing repository. The reference setup targets both Android and iOS; single-platform installation has not been validated in the reference documentation.

## Try the working demo

```sh
git clone --recurse-submodules https://github.com/hwdavr/mobile-harness-demo-app.git
cd mobile-harness-demo-app
```

Follow the [demo quick start](https://github.com/hwdavr/mobile-harness-demo-app#quick-start) for native platform prerequisites and local configuration. Android and iOS verification require their respective development tools; iOS simulator builds require an appropriate macOS environment. Start the coding agent at the consuming project's root.

## Create a new project

```sh
git clone https://github.com/hwdavr/mobile-harness-engineering.git
cd mobile-harness-engineering
python3 harness/scripts/init-project.py --output ../acme-tasks --name "Acme Tasks" \
  --android-package com.acme.tasks --ios-target AcmeTasks
```

Follow **Finish the setup** in the generated README. The initializer creates a new project with a shared harness submodule and project-owned configuration; it does not copy the demo app's source code.

## Integrate into an existing project

From the consuming Git repository root:

```sh
git submodule add https://github.com/hwdavr/mobile-harness-engineering.git harness-core
python3 harness-core/harness/scripts/link-project.py
```

The linker connects shared harness paths. It reports conflicts without replacing real files; review those conflicts before retrying. Configure the project's own agent indexes, app configuration and supported agent hooks using the [demo integration guide](https://github.com/hwdavr/mobile-harness-demo-app#use-it-in-your-own-project).

Commit the submodule reference so the team uses a known harness revision. Review updates to the shared harness before advancing that reference.

## Next steps

- Understand the [architecture](architecture.md).
- Choose the appropriate [workflow](risk-based-workflows.md).
- Review the [verification requirements](quality-gates.md).
