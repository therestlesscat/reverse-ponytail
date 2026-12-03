"""24b: the reader moved into plugin/bin/ returns each blob whole (#24, part 1)."""

import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "bin"))
import reader  # noqa: E402


class CatBlobs(unittest.TestCase):
    def test_each_blob_is_read_whole_in_one_call(self):
        texts = ["a line\n", "no newline at the end", "", "two\nlines\n"]
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            subprocess.run(["git", "init", "-q", tmp], check=True, env=env, timeout=60)
            shas = []
            for text in texts:
                r = subprocess.run(["git", "-C", tmp, "hash-object", "-w", "--stdin"], input=text, text=True,
                                   capture_output=True, check=True, env=env, timeout=60)
                shas.append(r.stdout.strip())
            self.assertEqual(reader.cat_blobs(tmp, shas), dict(zip(shas, texts)))


if __name__ == "__main__":
    unittest.main()
