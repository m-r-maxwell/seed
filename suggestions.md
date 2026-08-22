# Suggestions

Below are three suggested next steps to improve the CLI and developer experience.

## Completed in the current prototype

- `inspect --format json` exposes the normalized schema to CI and other tools.
- YAML normalization and generator validation are shared by every CLI command.
- `generate --quiet` is silent on success and rejects unusable generator parameters before opening its output file.
- Unit tests cover quiet generation, JSON inspection, and invalid generator rejection.

## 1) Make generators pluggable / discoverable
- Purpose: allow new generator implementations to be added without changing core CLI code.
- Approach: define a simple plugin interface in `src/seed/generators/base.py` (e.g., `name`, `validate()`, `generate()`), and dynamically import modules from `src/seed/generators/*` to register available generators at runtime.
- Benefits: users can drop in custom generators (dates, complex dependencies, DB-backed lookups) and package them as separate modules.

## 2) Add relationships and business rules

- Allow fields to reference values generated earlier in a row or in a parent dataset.
- Add constraint validation and retry policies for rule failures.

---

These are the most natural next steps after the current CLI foundation.
