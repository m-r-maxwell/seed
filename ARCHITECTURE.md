# Seed v0.1 Architecture

## Core Principles

- Generator-centric design, with both field and coherent domain generators
- Declarative YAML configuration
- Plugin registry
- Deterministic generation with seeded RNG
- Extensible exporters
- Relationships and rules as first-class concepts

## Current Packages

- cli/
- config/
- generators/

The configuration loader normalizes YAML at one boundary, and the generator
registry owns both generator execution and parameter validation. CSV export is
currently part of the `generate` command.

`seed generators` exposes registry metadata for discovery. `people`, `products`,
and `orders` are domain generators; they yield records independently of the chosen writer.
The `output/` layer streams those records to console, CSV, or JSON.

An optional seed is propagated to field and domain generators so equivalent
commands/configurations reproduce output within the same Seed version.

## Future Packages

- engine/ (relationships and rules)
- exporters/ (formats beyond CSV)
- plugins/ (external generator discovery)

The YAML configuration is considered the primary public API of Seed.

## Planned Generators
- uuid
- sequence
- faker
- choice
- categorical
- normal
