# Archive

[Command center](../../GHOST6_COMMAND_CENTER.md)

[manifest.json](manifest.json) lists everything archived. It is empty: nothing was moved or deleted in the December 2026 reorganization. [Why, and what was considered](MIGRATION_2026-12-23.md).

To archive a file: check `python -m tools.ghost6_inventory show PATH`, run its tests, `git mv` it into this folder, add every manifest field, then run `python -m tools.ghost6_structure`. Recover with the manifest's `recovery` command.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/checkpoint/` | ARCHIVED | November checkpoint package |
| `docs/ghost6/11_archive/` | ACTIVE | Navigation and records for this category |
| `SYNC.md` | LEGACY | Dated status note, kept as history |
| `OPEN_LINEAR_ITEMS.md` | LEGACY | Dated status note, kept as history |
| `engines/sim_v6_recovered/` | LEGACY | Recovered sim_v6, kept for replay |
| `linear/` | LEGACY | Old Linear index |
| `unfinished_legacy/` | LEGACY | Notes on unfinished November work |
| `workflows/` | LEGACY | November prompts, specs and a skills snapshot |
<!-- /generated -->
