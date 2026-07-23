import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
VENDOR_ROOT = REPOSITORY_ROOT / "Vendor" / "NSCBuilder"
PINNED_COMMIT = "e9083e83383281bdd9e167d3141163dcc56b6710"
DENIED_EXTENSIONS = {
    ".exe",
    ".bat",
    ".cmd",
    ".nsp",
    ".nro",
    ".dll",
    ".rar",
    ".zip",
    ".keys",
}
DENIED_NAMES = {"keys.txt", "dev_keys.txt", "title.keys"}
DENIED_COMPONENTS = {"dbi", "drive", "mtp", "web", "bin", "_eel_"}


class VendorPolicyTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(
            VENDOR_ROOT.is_dir(),
            f"vendor root is missing: {VENDOR_ROOT}",
        )

    def test_upstream_commit_is_pinned(self):
        commit_file = VENDOR_ROOT / "UPSTREAM_COMMIT"
        self.assertTrue(commit_file.is_file(), "UPSTREAM_COMMIT is missing")
        self.assertEqual(commit_file.read_text(encoding="utf-8").strip(), PINNED_COMMIT)

    def test_upstream_license_is_mit(self):
        license_file = VENDOR_ROOT / "LICENSE"
        self.assertTrue(license_file.is_file(), "vendor LICENSE is missing")
        license_text = license_file.read_text(encoding="utf-8")
        self.assertIn("Permission is hereby granted, free of charge", license_text)

    def test_vendor_tree_contains_no_denied_content(self):
        violations = []
        for path in VENDOR_ROOT.rglob("*"):
            relative_path = path.relative_to(VENDOR_ROOT)
            lowered_parts = {part.lower() for part in relative_path.parts}
            if lowered_parts & DENIED_COMPONENTS:
                violations.append(f"denied path component: {relative_path}")
            if path.is_file() and path.suffix.lower() in DENIED_EXTENSIONS:
                violations.append(f"denied extension: {relative_path}")
            if path.is_file() and path.name.lower() in DENIED_NAMES:
                violations.append(f"denied filename: {relative_path}")

        self.assertEqual(violations, [], "\n".join(violations))

    def test_vendor_tree_contains_only_approved_source_roots(self):
        approved_root_entries = {"LICENSE", "PATCHES.md", "UPSTREAM_COMMIT", "patches", "py"}
        root_entries = {path.name for path in VENDOR_ROOT.iterdir()}
        self.assertEqual(root_entries, approved_root_entries)

        ztools_root = VENDOR_ROOT / "py" / "ztools"
        self.assertTrue(ztools_root.is_dir(), "vendored py/ztools source is missing")
        approved_ztools_entries = {"Fs", "lib", "nutFs", "squirrel.py"}
        ztools_entries = {path.name for path in ztools_root.iterdir()}
        self.assertEqual(ztools_entries, approved_ztools_entries)


if __name__ == "__main__":
    unittest.main()
