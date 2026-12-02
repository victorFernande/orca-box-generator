# Reviewable Box distribution

## Decision and scope — 2026-12-01

Select the existing universal `orca_box_generator-{version}-py3-none-any.whl`
for future OrcaCloud publication. Keep the standalone Python variants for
compatibility. The locally prepared release candidate is **1.4.5**. No package
has been published, uploaded or installed by this preparation.

The reviewed public 1.4.4 Python asset received a Medium result because its
20.83 MiB source exceeded the service's 8 MiB text-analysis limit. The scanner
did not read that file. This is a review coverage problem, not evidence that the
runtime source is dangerous or safe. The actual OrcaCloud editor accepted
`.whl` and `.py` during a read-only inspection; no changed package was saved.

The wheel puts each original Python module in an ordinary `.py` member and
keeps the seven existing NPZ mesh resources as separate nonexecutable package
data. No Python or JavaScript code is encoded, encrypted, compressed into
runtime strings, or dynamically reconstructed for this change. Ordinary wheel
ZIP compression does not hide source from archive-aware review tools.

## Preserved behavior

Apart from release version identifiers, all runtime source files,
geometry-source fingerprints, seven NPZ blobs,
24 approved vertex/index/normal digests, immutable array sharing, translated
right latch, prepared-preset acceleration and bounded cache behavior remain
unchanged. The ten offline language catalogs, page/dock controls, discreet
support footer, explicit-click browser opening and native permission/audit
behavior also remain unchanged. No user profiles or local plugin installation
are modified.

The complete binary bank remains 15,910,205 bytes. This wheel is not a claim of
a whole distribution smaller than 8 MiB: its executable source members are
individually far below that limit. The standalone Python variants still embed
the complete bank in base64 and remain unsuitable for that observed scan limit.

## Checks

- `build_wheel()` reads the completed archive, rejects Python members over
  8 MiB uncompressed and compiles the visible source without executing it.
- Existing isolated smoke tests verify wheel RECORD hashes, import only the
  extracted distribution, register the native page/dock and load every exact
  prepared part. They also generate edited Rugged parts without the source tree.
- The offline publisher checks the GitHub asset SHA-256 before reading wheel
  metadata. It requires the exact release version, canonical distribution name
  `orca-box-generator` and explicit import package `box_studio`, a universal
  pure-Python WHEEL tag, visible source below the review limit,
  and complete SHA-256/size RECORD coverage. It rejects unsafe/duplicate archive
  members and compiled executable modules without importing package code.
- Oversized standalone Python assets are rejected before publication even when
  their GitHub SHA-256, release version and plugin identity match.
- The publisher expands the literal `{version}` only after validating the
  semantic release tag. The future Box workflow selects the versioned wheel,
  uses ZIP MIME for transport, and preserves exact-commit CI approval and
  receipt/replay protections. Offline transport tests use fake services.
- Publication validates the configured nonzero canonical plugin UUID before
  accessing services and posts only to
  `/api/v1/plugin-publish/plugins/{plugin_id}/releases`. The response UUID/version
  check remains in force. The unscoped API is no longer used.

The previous wheel's display-style METADATA `Name: Orca Box Studio` was rejected
by the bundled `uv` resolver. Candidate 1.4.5 uses the valid Python distribution
name independently of the unchanged marketplace title and page/dock names.
The owning native `read_wheel_plugin_metadata` accepts `py3-none-any`, gives
`Import-Name` priority and lets Cloud metadata override local name fallbacks.
A manually installed wheel can therefore show its canonical distribution name
as the local manager fallback. Native upgrade identity and restoration of
existing user presets when switching from `.py` to `.whl` remain untested.

Reproduce without changing OrcaSlicer:

```console
python -B -W error -m unittest discover -s tests -v
python -B -W error -m unittest discover -s scripts -p test_orcacloud_publish.py -v
python -B -W error scripts/build_and_install.py --no-install
```

## Alternatives measured

Keeping the original NPZ bytes embedded leaves the 20.83 MiB source unread by
the observed scanner. Removing or lazily regenerating the mesh bank would
change the requested acceleration and was rejected.

A throwaway stdlib LZMA preset-6 probe unpacked each existing NPZ into the same
three NPY byte-plane arrays, compressed a stored ZIP losslessly and verified
decompression identity. Across seven resources it produced 10,637,528 bytes,
before base64 or runtime code; the latch alone was 7,125,260 bytes. That measured
codec does not meet an 8 MiB standalone-source budget. This is not a claim that
all possible codecs have been exhausted. The existing wheel solves the source
coverage boundary without changing data codecs or the performance path.

## Local candidate evidence

The unchanged-runtime baseline completed 265 tests in 1063.401 seconds with one
optional isolated Chromium cascade check skipped. After the version/packaging
metadata changes, all seven distribution tests and 18 offline publisher tests
passed; `build_and_install.py --no-install` and the bundled `uv --offline
--no-cache --no-config pip install --dry-run --no-deps` also passed.

The 1.4.5 wheel is 15,915,867 bytes; its largest Python member is 187,563 bytes.
An isolated source-versus-wheel probe checked all seven resource blobs against
the original Git HEAD and compared all 24 decoded array hashes. Prepared
defaults never called regeneration and reused cached objects on repeat. The
single observations of geometry-loading time are measurements only, not a
native UI or general performance guarantee. Detailed local output is written
under `test-output/`, including `box-wheel-evidence.json` and the test logs.

## OrcaCloud homologation observed — 2026-12-02

The separately submitted private [Homolog_Orca Box Studio 1.4.5](https://cloud.orcaslicer.com/app/plugins/shared-plugins/5e245bc0-316a-45f2-a947-93176d7b1d64)
shows **Low risk**. Every displayed code-signal category is Low. The public
[Box listing](https://cloud.orcaslicer.com/app/plugins/shared-plugins/559865ca-0508-42ea-9651-387b4718fae7)
still shows **1.4.4 / Medium risk**, explicitly because its 20.8 MB standalone
source was not read. These are two different records; the private result does
not change the public listing or guarantee runtime safety.

Release documentation was refreshed on 2026-12-02. README content is embedded
in wheel METADATA, so a rebuild changes METADATA and RECORD compared with the
private candidate. All executable source, mesh resources and offline catalogs
must still match that reviewed candidate byte for byte. The final public
package requires its own scan and a matching publication receipt.

The release-preparation rebuild contains 16 Python modules; its largest source
member is 187,563 bytes. It is 15,916,052 bytes in total, SHA-256
`ab353d17a12acd3a90bab9e80a25da851217186752bd3a0a198626b7fb9c4e7d`.
Archive comparison confirms that only METADATA and RECORD differ from the
private candidate. All 16 source modules, seven NPZ resources and ten offline
catalogs match it exactly. Compared with public 1.4.4, the only runtime-source
changes are the three release version strings. An offline dry run of the
OrcaSlicer-bundled `uv` accepts this final wheel without installing it.

## External validation at release preparation

A successful local build or source-size check is not an official Low risk
classification. At release preparation, a public release and actual OrcaCloud
rescan are required to determine whether its scanner reads every wheel source
member and whether other findings exist. The service also mentions unreadable
binary files in the same code signal; even ordinary NPZ mesh data may therefore
still produce a Medium result. Separating data is a transparent packaging fix,
not a promise to suppress that finding. Native Orca installation, GPU latency
and physical printing have not been newly validated by this packaging change.
