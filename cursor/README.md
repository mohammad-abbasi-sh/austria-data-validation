# Using this skill outside Claude

- **Cursor**: copy `austria-data-validation.mdc` into `.muse/rules/` in
  your project (or reference it from your rules). The rule tells Cursor to
  run the bundled Python checker instead of shape-guessing.
- **Windsurf**: paste the body of the `.mdc` file into `.windsurfrules`.
- **Cline**: paste it into `.muserules`.
- **Continue**: add it as a rule in `.continue/rules/austria-data-validation.md`.
- **Any agent with shell access**: the checker is a single stdlib-only
  Python file — `check`, `detect`, `format`, and `audit` subcommands,
  `--json` output, exit codes 0/1/2.
