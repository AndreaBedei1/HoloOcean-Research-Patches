# Reproducibility and archiving

For each experiment retain the patch project commit, profile, resulting Git tree hash, `provenance.json`, Unreal and compiler versions, Python package list (`logs/python-packages.txt`), executable SHA-256, scenario file, and the simulator test report. Record tick rate, world, sensor parameters, seeds, and any bridge-level drag compensation. The machine-readable receipt includes patch SHA-256 and the upstream commit. The build may encode host paths or timestamps, so independently rebuilt executables can have different hashes.

Use the same Python version and set `PIP_CONSTRAINT` to an absolute path to the earlier `logs/python-packages.txt` when reproducing its dependency resolution. Set the recorded compiler and SDK versions explicitly on the installer command line.

Keep raw build logs in the private experiment record, where local paths and restricted diagnostics can be preserved. When publishing evidence, use a reviewed summary and hash the original logs. Distribute the patches, scripts, tests, notices and metadata through this project. Obtain upstream source and cooked content through the authorized upstream channels. [Third-party notices](../THIRD_PARTY_NOTICES.md).

The v1.0.0 Zenodo archive contains the same 28 source files as the tagged GitHub archive at `eb4fa65dcdcc79c6848f1e08bf7f8118477d3864`. The SHA-256 of the Zenodo ZIP is `39798d5b6000a1536cf8c89c645f43a56a90371755a6171a6b01a51e82784e10`. [Zenodo release archive](https://doi.org/10.5281/zenodo.24687594) · [GitHub release](https://github.com/AndreaBedei1/HoloOcean-Research-Patches/releases/tag/v1.0.0).

Version 1.1.0 archives the original research patches. Use its source comparison and per-file hashes to reconstruct the historical delta. The v1.0.0 Windows runtime results and the campaign's original executable each have their own recorded identity. [Source comparison](SONAR_PATCH_COMPARISON.md) · [Historical provenance](historical-provenance.json).

Enable and verify the repository's Zenodo integration before publishing a release. Zenodo uses `.zenodo.json` in preference to `CITATION.cff` for release metadata. Keep their shared fields in agreement and update the CFF version to match the GitHub release tag. Check the archived commit and verify the version and concept DOIs once Zenodo processes the release. Cite the version DOI for an experiment, and the concept DOI for the software series. [Zenodo GitHub workflow](https://help.zenodo.org/docs/github/) · [Zenodo metadata precedence](https://help.zenodo.org/docs/github/describe-software/zenodo-json/).
