## Summary

<!-- What changed and why. Link related issues. -->

## Affected implementation(s)

- [ ] Python (`python/`)
- [ ] Node (`node/`)
- [ ] Docs / examples / packaging

## Testing

<!-- Commands you ran. Both suites must pass for behaviour changes. -->

```sh
cd python && uv run pytest
cd node && npm test
```

## Checklist

- [ ] Behaviour is mirrored in Python and Node
- [ ] Tests added/updated in both suites, counts kept in parity
- [ ] `docs/` updated for user-visible changes
- [ ] `CHANGELOG.md` updated under `Unreleased`
- [ ] No secrets or private account data included
- [ ] stdout still carries only JSON-RPC; logs go to stderr
