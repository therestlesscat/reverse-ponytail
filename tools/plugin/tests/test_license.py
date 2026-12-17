"""The license (#74): stated where GitHub reads it, in what an agent installs, and in the manifest, the same in each."""

import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def read(*path):
    with open(os.path.join(ROOT, *path), "rb") as f:
        return f.read().replace(b"\r\n", b"\n")  # a Windows checkout may hold CRLF


class License(unittest.TestCase):
    def test_the_plugin_carries_the_repositorys_license(self):
        # Either agent installs plugin/ alone, so the file at the root does not reach a user.
        self.assertEqual(read("plugin", "LICENSE"), read("LICENSE"))

    def test_the_manifest_names_the_license_the_file_holds(self):
        manifest = json.loads(read("plugin", ".claude-plugin", "plugin.json"))
        self.assertEqual(manifest.get("license"), "MIT")
        self.assertTrue(read("LICENSE").startswith(b"MIT License\n\nCopyright (c) "))

    def test_the_license_is_whole(self):
        # The two files could lose the same paragraph and still be equal.
        text = read("LICENSE")
        for part in (b"Permission is hereby granted, free of charge, to any person obtaining a copy",
                     b"The above copyright notice and this permission notice shall be included in all",
                     b'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND'):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
