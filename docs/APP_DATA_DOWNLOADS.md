# App data downloads

The LiveMoon app obtains the numerical FeO/TiO2 layer from versioned GitHub Release
assets in this study repository. The app contains a small pinned descriptor and
does not contain the approximately 221 MB numerical product. First-party licensing
remains undefined; all third-party source notices are preserved.

No GitHub Actions workflow, Git LFS, Packages storage, paid CDN or paid fallback
is configured. Building and publishing use the operator's local computer. GitHub
Releases currently have no metered release storage/bandwidth quota, subject to
GitHub's acceptable-use policy. No perpetual availability guarantee is implied.

## Build locally

Use Python 3.11 or later and the app workspace's reviewed source products:

```sh
python3 scripts/package_app_data.py \
  --native ../livemoon/frontends/ios/moon-ios-test/MoonIOSTestApp/Resources/AtlasAbundanceNative \
  --study ../livemoon/frontends/ios/moon-ios-test/MoonIOSTestApp/Resources/AtlasAbundance \
  --notices THIRD_PARTY_NOTICES.md \
  --version composition-v2 \
  --output work/composition-v2
```

The builder checks the manifests pinned by the app, verifies every original file,
and independently decodes the complete pack before writing its descriptor. Output
contains `composition-v2.lmcomp`, `CompositionDownload.json` and `SHA256SUMS`.
The binary pack belongs in Release assets and remains outside Git history.
The descriptor must match the copy shipped in the app. Each corrected pack needs
a new version, descriptor and app pin; existing assets must remain unchanged.

The `LMCOMP1` format is an eight-byte ASCII magic (`LMCOMP1` and newline), a
four-byte little-endian inventory length, canonical UTF-8 JSON inventory, then
the ordered stored payloads. Entries declare their fixed relative path, stored
and uncompressed lengths, SHA-256 and `copy` or raw `deflate` encoding. Existing
zlib tiles are retained exactly. The pack contains numerical files and notices;
rendered palette images and app code are excluded. The app checks the complete
pack, inventory and original-file hashes before atomic activation. Source means,
coverage masks and the separate experimental predictions retain their meanings.

## Download and extract for research

The native numerical tiles and coarse study fields are distributed in the Release
pack. Use the descriptor tracked in `data/app-download.json` to verify it. The
extractor checks the whole pack, inventory, source manifests and every file hash
before exposing the extracted directory. It refuses an existing destination and
changes no numerical samples, masks or colours.

After the repository and release are public:

```sh
mkdir -p work/downloads
curl --fail --location --output work/downloads/composition-v2.lmcomp \
  https://github.com/livemoon-space/lunar-composition-study/releases/download/composition-v2/composition-v2.lmcomp
python3 scripts/unpack_app_data.py work/downloads/composition-v2.lmcomp \
  --output work/composition-v2-extracted
```

During private development, an authorized operator can obtain the same asset
before running the extractor:

```sh
gh release download composition-v2 --repo livemoon-space/lunar-composition-study \
  --pattern composition-v2.lmcomp --dir work/downloads
```

The extracted `AtlasAbundanceNative` folder can be passed to `scripts/build_maps.py`.
The `AtlasAbundance` folder retains the optional coarse predictions and their
quality/error fields. `THIRD_PARTY_NOTICES.md` accompanies both products.

## Publish

Commit the packaging changes, create an immutable `composition-v2` tag, and push
the commit/tag. The GitHub CLI account needs access to this repository and
**Contents: read and write**. The app never receives that credential.

```sh
python3 scripts/publish_app_data.py work/composition-v2
```

This creates a draft. After reviewing its three assets and notices, publish it
in GitHub, or pass `--publish` when creating the release. The script refuses to
overwrite an existing release. A private repository requires authenticated
downloads; anonymous app delivery becomes available when the repository and its
release are public. Repository visibility is a separate owner-controlled step.

## Acceptance

The app requests the exact tagged asset only after Download is selected in Atlas
or Settings. A bounded streaming transfer shows progress and supports cancellation.
Installation verifies the pinned bytes and stages a complete private directory;
failure leaves no newly usable layer. Once installed it works offline and can be
removed in Settings. A failed or cancelled request cannot enable a layer.

Local acceptance in the app workspace:

```sh
bash scripts/run_composition_delivery_tests.sh \
  ../lunar-composition-study/work/composition-v2/composition-v2.lmcomp \
  ../lunar-composition-study/work/composition-v2/CompositionDownload.json
```

Complete a genuine anonymous download after public publication, then verify
cancellation/retry, offline relaunch, layer appearance and removal on a device.

References: [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases),
[usage policy](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies#9-excessive-bandwidth-use).
