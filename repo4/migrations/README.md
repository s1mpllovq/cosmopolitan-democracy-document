# Migrations

- `update_registry_red4.py` — fixed: writes `gates.anchor2.inherited_nom`, `gates.rent_decay.ladder_denom_final`, `decline_factor`, `growth_factor` (historical migration from red.3 to red.4).
- Final `registry.yaml` in repo root is the source of truth for red.5; pipeline scripts read it directly. Migration scripts are provenance only and are not needed to rebuild.
