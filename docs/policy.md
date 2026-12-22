# Policy reference

Use UTF-8 JSON at `.changescope.json`. The loader rejects duplicate keys, unknown fields and invalid types. Omitted keys keep the defaults below. An explicit list replaces its default. All globs are case-sensitive, use forward slashes and start at the repository root. Use `**/*.py` for Python files at any depth. `?` and bracket expressions work within a single path component. There are no negated patterns.

| Key | Default | Behavior |
| --- | --- | --- |
| `allowed_paths` | [] | Empty allows all. Otherwise each path must match at least one pattern. |
| `denied_paths` | See below | Block matching paths, including deletions and moves. |
| `max_files`, `max_added_lines`, `max_deleted_lines` | Unset | Each takes a non-negative integer. Equality passes. |
| `required_paths` | [] | Each glob requires a file with added lines in a nonempty diff. |
| `require_tests_when` | [] | Any trigger requires new content in a test path. |
| `test_paths` | `**/tests/**`, `**/test_*.py`, `**/*.test.*`, `**/*.spec.*` | Any one may satisfy the rule. |
| `require_changelog_when` | [] | Same trigger semantics for release notes. |
| `changelog_paths` | `CHANGELOG.md`, `docs/changelog.md` | Any one may satisfy the rule. |
| `todo_scan` | false | Warn on added TODO, FIXME or HACK markers in common comment forms. |
| `secret_scan` | true | Check added text for a few common credential shapes. |
| `forbidden_patterns` | [] | Python regular expressions searched on each added line. Use trusted patterns only. |
| `lockfile_requires_manifest` | false | Pair npm, yarn, pnpm, Poetry, uv, Pipenv, Cargo and Go lockfiles with their manifest in the same directory. |

Default denied globs are `**/*.env`, `**/.env.*`, `**/*.pem`, `**/*.key`, `**/*.p12`, `**/*.pfx`, `**/id_rsa` and `**/id_ed25519`. This includes templates like `.env.example`. Adjust the list deliberately if your team commits templates.

`--config FILE` accepts a path relative to the current directory. `--policy-ref REF` loads the root configuration from an existing commit and fails if it is missing. With neither flag, the local working copy of the policy is used, even for staged and branch checks. `init` writes a suggested team policy with budgets and test rules in addition to the built-in defaults.

The Action expects a pull request checkout, Python 3.10+ and Git. The optional `base` input defaults to the PR base SHA. Set `strict: 'true'` to block warnings. The JSON format lists file status (`A M D R T ?`), counts and finding codes. Untracked files have status `?`. Paths must be UTF-8. Use normal-sized source diffs as the full patch is held in memory.
