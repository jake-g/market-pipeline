"""Unit tests for git_maintenance.py."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if SCRIPTS_DIR not in sys.path:
  sys.path.insert(0, SCRIPTS_DIR)

import git_maintenance


def _init_temp_repo(root: Path) -> Path:
  """Initializes a real throwaway git repo with two commits."""
  subprocess.run(["git", "init", "-b", "main"],
                 cwd=root,
                 check=True,
                 capture_output=True)
  subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
  subprocess.run(["git", "config", "user.email", "test@example.com"],
                 cwd=root,
                 check=True)
  data = root / "sample.tsv"
  data.write_text("col1\tcol2\n" + "hello\tworld\n" * 500, encoding="utf-8")
  subprocess.run(["git", "add", "sample.tsv"], cwd=root, check=True)
  subprocess.run(["git", "commit", "-m", "init"],
                 cwd=root,
                 check=True,
                 capture_output=True)
  data.write_text("col1\tcol2\n" + "hello\tworld\n" * 505, encoding="utf-8")
  subprocess.run(["git", "add", "sample.tsv"], cwd=root, check=True)
  subprocess.run(["git", "commit", "-m", "second"],
                 cwd=root,
                 check=True,
                 capture_output=True)
  return root / ".git"


class TestGitMaintenance(unittest.TestCase):
  """Tests for git storage inspection, configuration, compaction, and backup."""

  def test_parse_count_objects(self) -> None:
    sample = ("count: 12\n"
              "size: 4096\n"
              "in-pack: 500\n"
              "packs: 3\n"
              "size-pack: 102400\n"
              "prune-packable: 0\n"
              "garbage: 0\n")
    parsed = git_maintenance.parse_count_objects(sample)
    self.assertEqual(parsed["count"], 12)
    self.assertEqual(parsed["size"], 4096)
    self.assertEqual(parsed["packs"], 3)
    self.assertEqual(parsed["size-pack"], 102400)

  def test_evaluate_warnings_and_needs_compaction(self) -> None:
    bad = git_maintenance.RepoStats(
        name="public (.git)",
        git_dir=Path("/tmp/.git"),
        total_bytes=1500 * 1024 * 1024,
        pack_count=3,
        size_pack_kib=1200 * 1024,
        loose_count=500,
        loose_kib=200 * 1024,
        core_compression=0,
        pack_window=10,
    )
    warnings = git_maintenance.evaluate_warnings(bad)
    self.assertEqual(len(warnings), 4)
    self.assertTrue(git_maintenance.needs_compaction(bad))

    healthy = git_maintenance.RepoStats(
        name="public (.git)",
        git_dir=Path("/tmp/.git"),
        total_bytes=200 * 1024 * 1024,
        pack_count=1,
        size_pack_kib=190 * 1024,
        loose_count=5,
        loose_kib=128,
        core_compression=-1,
        pack_window=250,
    )
    self.assertEqual(git_maintenance.evaluate_warnings(healthy), [])
    self.assertFalse(git_maintenance.needs_compaction(healthy))

  def test_configure_compact_and_backup_on_temp_repo(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp) / "repo"
      root.mkdir()
      git_dir = _init_temp_repo(root)

      # Force uncompressed setting initially, then verify compact overrides it.
      subprocess.run(
          ["git", f"--git-dir={git_dir}", "config", "core.compression", "0"],
          check=True,
      )
      before_stats = git_maintenance.collect_repo_stats("test", git_dir)
      self.assertEqual(before_stats.core_compression, 0)

      with patch.object(git_maintenance,
                        "is_pipeline_running",
                        return_value=False):
        rc = git_maintenance.main(
            ["--repo-root",
             str(root), "compact", "--window=50", "--depth=20"])
      self.assertEqual(rc, 0)

      after_stats = git_maintenance.collect_repo_stats("test", git_dir)
      self.assertEqual(after_stats.core_compression, -1)
      self.assertEqual(after_stats.pack_window, 250)
      self.assertEqual(after_stats.pack_count, 1)
      self.assertEqual(after_stats.loose_count, 0)

      top_exts, top_paths = git_maintenance.collect_top_paths(git_dir, limit=5)
      self.assertTrue(any(ext == ".tsv" for ext, _ in top_exts))
      self.assertTrue(any(path == "sample.tsv" for path, _ in top_paths))

      backup_dir = Path(tmp) / "backups"
      archive = git_maintenance.create_git_backup(root, backup_dir)
      self.assertTrue(archive.exists())
      self.assertGreater(archive.stat().st_size, 0)

  def test_compact_refuses_when_pipeline_active(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp) / "repo"
      root.mkdir()
      _init_temp_repo(root)
      with patch.object(git_maintenance,
                        "is_pipeline_running",
                        return_value=True):
        rc = git_maintenance.main(["--repo-root", str(root), "compact"])
      self.assertEqual(rc, 2)

  def test_prune_pngs_requires_confirmation(self) -> None:
    rc = git_maintenance.main(["prune-pngs"])
    self.assertEqual(rc, 2)


if __name__ == "__main__":
  unittest.main()
