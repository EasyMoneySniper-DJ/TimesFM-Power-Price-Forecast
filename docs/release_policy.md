# Public Release Policy

## One-generation lag policy

The public GitHub repository is a **downstream, sanitized mirror** of the private
research/production codebase. It is intentionally kept **one model generation
behind** the local production model.

### Generation rules

- Internal production generation `N` remains private.
- The public repository may publish only content from generation `<= N - 1`.
- When internal production advances to generation `N + 1`, the previous
  generation `N` becomes eligible for public release after sanitization.
- Latest production weights, data, feature definitions, calibration artifacts,
  and tuned parameters must not be copied into the public repository until the
  next internal generation exists and the release review is complete.

### Current state

The current public baseline is a model-agnostic reference implementation with a
synthetic demo backend. It does not contain production weights, private data, or
the latest internally tuned model.

Generation metadata is recorded in `PUBLIC_RELEASE.json`. The current public
baseline is generation `0`; every future public candidate must satisfy:

```text
public_generation <= internal_production_generation - 1
```

### Release checklist

Before updating the public repository:

1. Confirm the public candidate is at least one generation behind the current
   internal production generation (update `PUBLIC_RELEASE.json` accordingly).
2. Confirm no production weights, checkpoints, data files, customer identifiers,
   credentials, or internal paths are included.
3. Replace restricted model backends with a license-compatible or synthetic
   backend.
4. Remove or defer any feature that belongs to the latest private generation.
5. Run tests, `gitleaks`, `trufflehog`, and a final manual diff review.
6. Record the release note without disclosing the internal production roadmap.

### GitHub controls (recommended)

- Keep the production codebase in a separate private repository.
- Do not add the public repository as a push remote in the production checkout.
- Use a dedicated sanitized export directory and review every file before push.
- Protect `main` with review requirements where possible.
- Never commit secrets, data, or model artifacts; rotate any accidentally exposed
  credential immediately.
