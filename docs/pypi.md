# AgenticCRE

AgenticCRE provides a Python package and command-line interface for research on
cis-regulatory elements. The beta targets Python 3.10–3.12 on Linux and Apple
Silicon macOS. The base installation includes PyTorch and single-cell analysis
libraries, so allow space for their dependencies.

## Check an installation offline

Run these commands in the environment where you installed the package.
They require no login, model files or API key.

```console
agenticcre --version
python -m agenticcre --help
agenticcre fetch-data --list
```

The last command lists data availability. Checkpoints and external datasets
are separate downloads. Some workflows also require optional packages or
external software. Live agent sessions can incur charges. Review your
credentials and the [setup guide](https://github.com/royerlab/agenticCRE#start-here)
before starting one.

See the [documentation](https://github.com/royerlab/agenticCRE/tree/main/docs),
[limitations](https://github.com/royerlab/agenticCRE/blob/main/docs/limitations.md)
and [release notes](https://github.com/royerlab/agenticCRE/blob/main/CHANGELOG.md).
The MIT grant covers original AgenticCRE software. Review the bundled
[third-party notices](https://github.com/royerlab/agenticCRE/blob/main/THIRD_PARTY_NOTICES.md)
for upstream material and separate terms, including non-commercial terms.
