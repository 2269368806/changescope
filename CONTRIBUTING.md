# Contributing

Use Python 3.10+ with Git. Run these commands from the repository root.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m changescope demo
```

Include a passing and failing example for new rules. Use synthetic fixtures and check that reports omit source lines. Update [the reference](docs/policy.md) for any configuration change.
