# ChangeScope

**You asked for a navbar fix. Why did the tax calculation change?**

[Try the example](https://2269368806.github.io/changescope/) · [中文指南](README.zh-CN.md) · [Release downloads](https://github.com/2269368806/changescope/releases) · [Policy reference](docs/policy.md) · [GitHub Actions example](examples/pull-request.yml)

[![ChangeScope interactive example](assets/example.png)](https://2269368806.github.io/changescope/)

Run one command after an AI coding session or before you open a pull request. ChangeScope checks every changed path against the task, including new files and the original paths of renames. It works locally with Python 3.10+ and Git. No model, account or runtime packages required.

```sh
changescope check --only 'src/nav/**' --only 'tests/**'
```

```text
ChangeScope FAIL  3 files  +24 -4  |  1 errors, 0 warnings
  M  src/nav/menu.ts  +8 -3
  M  src/billing/tax.ts  +1 -1
  A  tests/menu.spec.ts  +15 -0
  [error] path-outside-scope src/billing/tax.ts  Outside the selected task
    Separate this file or clarify the task boundary.
```

## Try it in 30 seconds

```sh
pipx install 'git+https://github.com/2269368806/changescope.git@v0.1.0'
changescope demo
```

Or download the [portable Python app](https://github.com/2269368806/changescope/releases/download/v0.1.0/changescope.pyz) and run `python changescope.pyz demo`. The simulated failure above exits successfully. No repository is needed for the demo.

| When | Command | Files reviewed |
| --- | --- | --- |
| An agent has finished | `changescope check` | Net tracked changes since HEAD plus non-ignored untracked files |
| Before committing | `changescope check --staged` | Index only |
| Working in a noisy checkout | `changescope check --tracked-only` | Tracked workspace changes only |
| Before opening a PR | `changescope check --base origin/main` | Committed changes from the merge base to HEAD |

Already had local edits? The workspace check includes them. Use a clean worktree to isolate an agent session. Run from any subdirectory. Quote globs to keep the shell from expanding them.

## Give the team a shared policy

Run `changescope init` once, then edit `.changescope.json` at the Git root. This example requires tests for source changes and leaves docs-only changes alone.

```json
{
  "require_tests_when": ["src/**"],
  "test_paths": ["tests/**", "src/**/*.spec.ts"],
  "max_files": 20,
  "max_added_lines": 600,
  "todo_scan": true
}
```

Patterns start at the repository root. `*` matches within one component. `**` spans zero or more components. Repeated `--only` arguments narrow the repository policy for one task. A deletion or a pure rename cannot satisfy a request for new test content.

## Automate the review

1. Commit `.changescope.json` to the base branch first.
2. Copy [the workflow](examples/pull-request.yml) into `.github/workflows/scope.yml`. The Action reads the policy from the PR base commit. It needs full Git history and read-only access to contents.
3. To check locally with the same policy, use `changescope check --base origin/main --policy-ref origin/main --format github`.

For pre-commit, use repo `https://github.com/2269368806/changescope`, rev `v0.1.0` and hook id `changescope`. Pass `--format json` to integrate with editors. Reports include filenames, counts and finding locations. Added source lines are omitted. Exit codes are `0` for pass, `1` for findings that block the check, and `2` for invalid input or tool failure.

## Limits

ChangeScope checks the resulting diff. It cannot attribute authorship, prevent writes, verify test quality or recover edits reverted before review. Binary content is skipped with a warning. The built-in credential check is a heuristic. Use a dedicated scanner for comprehensive coverage. Review policy files before running them, especially custom regular expressions. Keep PR workflows and action versions under review.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE)

For line-by-line notes, open your patch in [Hunkpaper](https://2269368806.github.io/hunkpaper/). Keep the portable .pyz outside your repository to avoid checking the download as an untracked file.
