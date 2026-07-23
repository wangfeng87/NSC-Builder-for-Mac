# Upstream adaptations

The source in this directory is synchronized from
[`julesontheroad/NSC_BUILDER`](https://github.com/julesontheroad/NSC_BUILDER) at
the revision recorded in `UPSTREAM_COMMIT`. Run `script/sync_upstream.sh` from
the repository to reproduce the import and apply the tracked patch.

## 0001-runtime-paths.patch

This patch changes bootstrap and runtime path selection only:

- `lib/Keys.py` loads the absolute file named by `NSCB_KEYS_PATH`. Legacy
  relative key-file lookup is used only when the environment variable is
  unset. The patch does not log or print key material.
- `squirrel.py` anchors library imports to its source directory and uses the
  absolute `NSCB_WORK_DIR` for its current directory, configuration files, and
  database output. If the variable is unset, its legacy source-directory work
  location remains available for direct upstream-compatible invocation.

The macOS wrapper exposes only selected local-processing operations. It will
capture engine output and disable Windows-only, device, Drive/MTP, network,
web/Eel, and console routes in a later integration layer; those behaviors are
not implemented by this source-import task.

No cryptographic algorithm, key derivation, encryption, decryption, signature,
hashing, or content-format logic is modified by the patch.
