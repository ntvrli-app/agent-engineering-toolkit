# Contributing

Start with a reproducible input, the command, expected outcome, observed exit code and Python/OS version. Use synthetic data. Consult [the security policy](SECURITY.md) for sensitive reports.

Submit changes through a pull request. Only contribute work you have the right to share under the project's [MIT License](LICENSE).

From a trusted checkout run:

```sh
python3 -m unittest discover -s tests -v
```

For a behavior change, add an example that distinguishes the old behavior from the intended result. Keep valid existing v1 fixtures readable, preserve fail-closed handling, and run the README quick start plus the blocked example. Review a clean checkout before choosing a release commit.

Maintenance priorities after v0.1 are to triage reproducible adoption issues, exercise supported Python/OS combinations, and add fixtures when a real handoff exposes an ambiguity. Consider a native Windows reader once contributors can test an equivalent filesystem boundary. Signing, transport and orchestration remain separate projects unless actual usage establishes a need.
