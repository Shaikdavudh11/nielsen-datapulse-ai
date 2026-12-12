# Default Branch Protection

GitHub branch rules are repository settings, not executable application code. For
repositories that support ruleset import, use `.github/rulesets/default-branch.json`
as the intended configuration.

Required policy:

- pull requests are required before merging to the default branch
- stale approvals are dismissed after new pushes
- the `Required PR checks` workflow job must pass
- branch deletion and non-fast-forward updates are blocked

Do not bypass these checks for feature work. Emergency changes should still use a
pull request with a written follow-up explaining why normal review was shortened.
