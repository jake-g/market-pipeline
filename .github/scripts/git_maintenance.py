"""Git repository storage audit, compaction, backup, and maintenance CLI.

Provides safe, non-destructive compaction (repacking with zlib compression and
wide delta windows) plus health checks for both the public ``.git`` repo and
the private ``.private_git`` Gitea repo. Designed to be called from ``Makefile``
targets (``make git-audit``, ``make git-compact``, ``make git-backup``) and as
a lightweight post-fetch threshold guard.
"""

import argparse
from dataclasses import dataclass
import datetime
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from typing import Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_PUBLIC_GIT_DIR = ".git"
DEFAULT_PRIVATE_GIT_DIR = ".private_git"

# Repo-local git settings that prevent uncompressed packs, multi-pack base
# duplication, and basename delta-window collisions across 350+ ticker TSVs.
RECOMMENDED_GIT_CONFIG: Dict[str, str] = {
    "core.compression": "-1",
    "pack.compression": "6",
    "pack.window": "250",
    "pack.depth": "50",
    "gc.autoPackLimit": "2",
    "gc.auto": "256",
}

DEFAULT_MAX_PACKS = 3
DEFAULT_MAX_LOOSE_MIB = 150.0
DEFAULT_PUBLIC_WARN_MIB = 1200.0
DEFAULT_PRIVATE_WARN_MIB = 600.0
DEFAULT_REPACK_WINDOW = 250
DEFAULT_REPACK_DEPTH = 50

ACTIVE_PIPELINE_MARKERS = (
    "market_fetcher.py",
    "run_portfolio_pipeline.sh",
)


@dataclass
class RepoStats:  # pylint: disable=too-many-instance-attributes
  """Snapshot of storage and configuration metrics for one git directory."""

  name: str
  git_dir: Path
  total_bytes: int
  pack_count: int
  size_pack_kib: int
  loose_count: int
  loose_kib: int
  core_compression: Optional[int]
  pack_window: Optional[int]

  @property
  def total_mib(self) -> float:
    """Returns total on-disk directory size in MiB."""
    return self.total_bytes / (1024.0 * 1024.0)

  @property
  def size_pack_mib(self) -> float:
    """Returns packed object storage size in MiB."""
    return self.size_pack_kib / 1024.0

  @property
  def loose_mib(self) -> float:
    """Returns loose object storage size in MiB."""
    return self.loose_kib / 1024.0


def _git_cmd(
    git_dir: Path,
    work_tree: Optional[Path],
    args: Sequence[str],
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
  """Executes a git command against ``git_dir`` and returns stdout/stderr."""
  cmd = ["git", f"--git-dir={git_dir}"]
  if work_tree is not None:
    cmd.append(f"--work-tree={work_tree}")
  cmd.extend(args)
  return subprocess.run(
      cmd,
      check=check,
      capture_output=True,
      text=True,
  )


def compute_dir_size_bytes(path: Path) -> int:
  """Recursively computes total file byte size under ``path``."""
  if not path.exists():
    return 0
  total = 0
  for root, _, filenames in os.walk(path):
    for fname in filenames:
      fpath = os.path.join(root, fname)
      try:
        if not os.path.islink(fpath):
          total += os.path.getsize(fpath)
      except OSError:
        continue
  return total


def parse_count_objects(stdout: str) -> Dict[str, int]:
  """Parses ``git count-objects -v`` key-value output into integers."""
  parsed: Dict[str, int] = {}
  for line in stdout.splitlines():
    if ":" not in line:
      continue
    key, raw_val = line.split(":", 1)
    key = key.strip()
    raw_val = raw_val.strip()
    try:
      parsed[key] = int(raw_val)
    except ValueError:
      continue
  return parsed


def _read_git_int_config(git_dir: Path, key: str) -> Optional[int]:
  """Reads an effective integer git config value, or None if unset."""
  proc = _git_cmd(git_dir, None, ["config", "--get", key], check=False)
  if proc.returncode != 0:
    return None
  try:
    return int(proc.stdout.strip())
  except ValueError:
    return None


def collect_repo_stats(name: str, git_dir: Path) -> RepoStats:
  """Collects disk usage, object counts, and compression config for a repo."""
  total_bytes = compute_dir_size_bytes(git_dir)
  proc = _git_cmd(git_dir, None, ["count-objects", "-v"])
  counts = parse_count_objects(proc.stdout)
  return RepoStats(
      name=name,
      git_dir=git_dir,
      total_bytes=total_bytes,
      pack_count=counts.get("packs", 0),
      size_pack_kib=counts.get("size-pack", 0),
      loose_count=counts.get("count", 0),
      loose_kib=counts.get("size", 0),
      core_compression=_read_git_int_config(git_dir, "core.compression"),
      pack_window=_read_git_int_config(git_dir, "pack.window"),
  )


def evaluate_warnings(
    stats: RepoStats,
    max_packs: int = DEFAULT_MAX_PACKS,
    max_loose_mib: float = DEFAULT_MAX_LOOSE_MIB,
    warn_total_mib: float = DEFAULT_PUBLIC_WARN_MIB,
) -> List[str]:
  """Evaluates storage health thresholds and returns warning strings."""
  warnings: List[str] = []
  if stats.core_compression == 0:
    warnings.append(
        f"{stats.name}: core.compression=0 disables zlib compression.")
  if stats.pack_count >= max_packs:
    warnings.append(f"{stats.name}: {stats.pack_count} fragmented packs "
                    f"(threshold >= {max_packs}).")
  if stats.loose_mib >= max_loose_mib:
    warnings.append(
        f"{stats.name}: {stats.loose_mib:.1f} MiB in {stats.loose_count} "
        f"loose objects (threshold >= {max_loose_mib:.0f} MiB).")
  if stats.total_mib >= warn_total_mib:
    warnings.append(f"{stats.name}: total size {stats.total_mib:.1f} MiB "
                    f"(threshold >= {warn_total_mib:.0f} MiB).")
  return warnings


def needs_compaction(
    stats: RepoStats,
    max_packs: int = DEFAULT_MAX_PACKS,
    max_loose_mib: float = DEFAULT_MAX_LOOSE_MIB,
) -> bool:
  """Returns True if a repo should be repacked to reclaim fragmented storage."""
  return (stats.core_compression == 0 or stats.pack_count >= max_packs or
          stats.loose_mib >= max_loose_mib)


def is_pipeline_running(
    markers: Sequence[str] = ACTIVE_PIPELINE_MARKERS,) -> bool:
  """Checks whether a market fetch pipeline process is currently running."""
  proc = subprocess.run(
      ["ps", "-eo", "args"],
      check=False,
      capture_output=True,
      text=True,
  )
  if proc.returncode != 0:
    return False
  own_pid = str(os.getpid())
  for line in proc.stdout.splitlines():
    if own_pid in line or "git_maintenance.py" in line:
      continue
    if any(marker in line for marker in markers):
      return True
  return False


def apply_recommended_config(git_dir: Path) -> None:
  """Applies repo-local compression and repack settings to ``git_dir``."""
  for key, val in RECOMMENDED_GIT_CONFIG.items():
    _git_cmd(git_dir, None, ["config", "--local", key, val])


def compact_repo(
    name: str,
    git_dir: Path,
    work_tree: Path,
    window: int = DEFAULT_REPACK_WINDOW,
    depth: int = DEFAULT_REPACK_DEPTH,
) -> Tuple[RepoStats, RepoStats]:
  """Re-enables compression and runs a single consolidated deep repack."""
  before = collect_repo_stats(name, git_dir)
  apply_recommended_config(git_dir)
  logger.info(
      "[%s] Compressing and consolidating %d pack(s) + %d loose object(s) "
      "(%.1f MiB before)...",
      name,
      before.pack_count,
      before.loose_count,
      before.total_mib,
  )
  _git_cmd(
      git_dir,
      work_tree,
      [
          "repack",
          "-a",
          "-d",
          "-f",
          f"--window={window}",
          f"--depth={depth}",
      ],
  )
  _git_cmd(git_dir, work_tree, ["gc", "--prune=now"])
  after = collect_repo_stats(name, git_dir)
  saved_mib = before.total_mib - after.total_mib
  logger.info(
      "[%s] Done: %.1f MiB -> %.1f MiB (saved %.1f MiB; packs=%d, loose=%d).",
      name,
      before.total_mib,
      after.total_mib,
      saved_mib,
      after.pack_count,
      after.loose_count,
  )
  return before, after


def collect_top_paths(
    git_dir: Path,
    limit: int = 10,
) -> Tuple[List[Tuple[str, int]], List[Tuple[str, int]]]:
  """Computes top on-disk extensions and paths across all git objects."""
  rev_proc = _git_cmd(git_dir, None, ["rev-list", "--objects", "--all"])
  sha_to_path: Dict[str, str] = {}
  for line in rev_proc.stdout.splitlines():
    parts = line.split(" ", 1)
    if len(parts) == 2 and parts[0] not in sha_to_path:
      sha_to_path[parts[0]] = parts[1]

  if not sha_to_path:
    return [], []

  batch_input = "\n".join(sha_to_path.keys()) + "\n"
  cat_proc = subprocess.run(
      [
          "git",
          f"--git-dir={git_dir}",
          "cat-file",
          "--batch-check=%(objecttype) %(objectname) %(objectsize:disk)",
      ],
      input=batch_input,
      check=True,
      capture_output=True,
      text=True,
  )

  ext_bytes: Dict[str, int] = {}
  path_bytes: Dict[str, int] = {}
  for line in cat_proc.stdout.splitlines():
    parts = line.split()
    if len(parts) != 3 or parts[0] != "blob":
      continue
    sha = parts[1]
    try:
      disk_size = int(parts[2])
    except ValueError:
      continue
    rel_path = sha_to_path.get(sha, "")
    if not rel_path:
      continue
    ext = Path(rel_path).suffix.lower() or "(no ext)"
    ext_bytes[ext] = ext_bytes.get(ext, 0) + disk_size
    path_bytes[rel_path] = path_bytes.get(rel_path, 0) + disk_size

  top_exts = sorted(ext_bytes.items(), key=lambda kv: kv[1],
                    reverse=True)[:limit]
  top_paths = sorted(path_bytes.items(), key=lambda kv: kv[1],
                     reverse=True)[:limit]
  return top_exts, top_paths


def create_git_backup(
    repo_root: Path,
    output_dir: Path,
    include_private: bool = True,
) -> Path:
  """Creates a compressed tar.gz archive of git metadata directories."""
  output_dir.mkdir(parents=True, exist_ok=True)
  stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
  archive_path = output_dir / f"market-pipeline_git_backup_{stamp}.tar.gz"
  targets = [repo_root / DEFAULT_PUBLIC_GIT_DIR]
  if include_private:
    priv = repo_root / DEFAULT_PRIVATE_GIT_DIR
    if priv.exists():
      targets.append(priv)

  logger.info("Creating git metadata backup archive: %s", archive_path)
  with tarfile.open(archive_path, "w:gz") as tar:
    for target in targets:
      if target.exists():
        logger.info("  Archiving %s...", target.name)
        tar.add(target, arcname=target.name)

  archive_mib = archive_path.stat().st_size / (1024.0 * 1024.0)
  logger.info("Backup complete: %s (%.1f MiB).", archive_path, archive_mib)
  return archive_path


def _discover_repos(repo_root: Path) -> List[Tuple[str, Path, float]]:
  """Returns list of ``(label, git_dir, warn_mib)`` for existing git dirs."""
  repos: List[Tuple[str, Path, float]] = []
  pub = repo_root / DEFAULT_PUBLIC_GIT_DIR
  if pub.exists():
    repos.append(("public (.git)", pub, DEFAULT_PUBLIC_WARN_MIB))
  priv = repo_root / DEFAULT_PRIVATE_GIT_DIR
  if priv.exists():
    repos.append(("private (.private_git)", priv, DEFAULT_PRIVATE_WARN_MIB))
  return repos


def cmd_audit(args: argparse.Namespace) -> int:
  """Runs read-only storage health audit across public and private repos."""
  repo_root = Path(args.repo_root).resolve()
  all_warnings: List[str] = []
  total_mib = 0.0

  for label, git_dir, warn_mib in _discover_repos(repo_root):
    stats = collect_repo_stats(label, git_dir)
    total_mib += stats.total_mib
    logger.info(
        "%s: total=%.1f MiB | packs=%d (%.1f MiB) | loose=%d (%.1f MiB) | "
        "core.compression=%s | pack.window=%s",
        label,
        stats.total_mib,
        stats.pack_count,
        stats.size_pack_mib,
        stats.loose_count,
        stats.loose_mib,
        stats.core_compression,
        stats.pack_window,
    )
    all_warnings.extend(
        evaluate_warnings(
            stats,
            max_packs=args.max_packs,
            max_loose_mib=args.max_loose_mib,
            warn_total_mib=warn_mib,
        ))
    if args.top_paths > 0:
      top_exts, top_paths = collect_top_paths(git_dir, limit=args.top_paths)
      ext_summary = ", ".join(
          f"{ext}={sz / (1024 * 1024):.1f} MiB" for ext, sz in top_exts)
      logger.info("  Top extensions: %s", ext_summary)
      for rel_path, sz in top_paths:
        logger.info("  Top path: %7.2f MiB  %s", sz / (1024 * 1024), rel_path)

  pre_filter = repo_root / ".private_git.pre_filter"
  if pre_filter.exists():
    pf_mib = compute_dir_size_bytes(pre_filter) / (1024.0 * 1024.0)
    total_mib += pf_mib
    all_warnings.append(
        f"Stale backup directory .private_git.pre_filter uses {pf_mib:.1f} MiB."
    )

  logger.info("Combined git metadata footprint: %.1f MiB.", total_mib)
  if all_warnings:
    for warning in all_warnings:
      logger.warning("WARN: %s", warning)
    logger.info("Run 'make git-compact' to safely compress and consolidate.")
    return 1 if args.strict else 0

  logger.info("All git storage health checks passed.")
  return 0


def cmd_configure(args: argparse.Namespace) -> int:
  """Applies recommended repo-local git config to public and private repos."""
  repo_root = Path(args.repo_root).resolve()
  for label, git_dir, _ in _discover_repos(repo_root):
    apply_recommended_config(git_dir)
    logger.info("[%s] Applied recommended repo-local git compression settings.",
                label)
  return 0


def cmd_compact(args: argparse.Namespace) -> int:
  """Safely compacts public and private git repos without rewriting history."""
  repo_root = Path(args.repo_root).resolve()
  if not args.force and is_pipeline_running():
    logger.error(
        "Active fetch pipeline detected; aborting git-compact to avoid race "
        "conditions. Re-run after make fetch finishes (or pass --force).")
    return 2

  total_saved = 0.0
  for label, git_dir, _ in _discover_repos(repo_root):
    before, after = compact_repo(
        label,
        git_dir,
        repo_root,
        window=args.window,
        depth=args.depth,
    )
    total_saved += before.total_mib - after.total_mib

  logger.info("Total space reclaimed across repos: %.1f MiB.", total_saved)
  return 0


def cmd_check(args: argparse.Namespace) -> int:
  """Fast threshold check; optionally auto-compacts fragmented repos."""
  repo_root = Path(args.repo_root).resolve()
  to_compact: List[Tuple[str, Path]] = []
  for label, git_dir, _ in _discover_repos(repo_root):
    stats = collect_repo_stats(label, git_dir)
    if needs_compaction(
        stats,
        max_packs=args.max_packs,
        max_loose_mib=args.max_loose_mib,
    ):
      to_compact.append((label, git_dir))
      logger.warning(
          "[%s] Maintenance threshold reached (packs=%d, loose=%.1f MiB, "
          "compression=%s).",
          label,
          stats.pack_count,
          stats.loose_mib,
          stats.core_compression,
      )

  if not to_compact:
    logger.info("Git storage healthy (no compaction needed).")
    return 0

  if not args.auto_compact:
    logger.info("Run 'make git-compact' to consolidate packfiles.")
    return 0

  if not args.force and is_pipeline_running():
    logger.warning("Skipping auto-compact while fetch pipeline is active; run "
                   "'make git-compact' manually once idle.")
    return 0

  for label, git_dir in to_compact:
    compact_repo(label, git_dir, repo_root)
  return 0


def cmd_backup(args: argparse.Namespace) -> int:
  """Creates a compressed archive of .git and .private_git metadata."""
  repo_root = Path(args.repo_root).resolve()
  out_dir = Path(args.output_dir).expanduser().resolve()
  create_git_backup(repo_root, out_dir, include_private=not args.public_only)
  return 0


def cmd_prune_pngs(args: argparse.Namespace) -> int:
  """Strips dead historical PNG blobs via git-filter-repo (opt-in rewrite)."""
  if not args.confirm_rewrite:
    logger.error(
        "prune-pngs rewrites git history and requires a force-push. "
        "Create a backup with 'make git-backup' first, then re-run with "
        "--confirm-rewrite.")
    return 2

  if shutil.which("git-filter-repo") is None:
    logger.error(
        "git-filter-repo not found on PATH. Install with 'brew install "
        "git-filter-repo'.")
    return 2

  repo_root = Path(args.repo_root).resolve()
  if not args.force and is_pipeline_running():
    logger.error("Active fetch pipeline detected; refusing to rewrite history.")
    return 2

  # Save current rendered PNGs so they can be restored into HEAD afterward.
  stash_dir = repo_root / ".png_prune_stash"
  target_globs = ["reports/news/rendered"]
  if args.include_private:
    target_globs.append("portfolios/plots")

  if stash_dir.exists():
    shutil.rmtree(stash_dir)
  for rel in target_globs:
    src = repo_root / rel
    if src.exists():
      shutil.copytree(src, stash_dir / rel)

  pub_git = repo_root / DEFAULT_PUBLIC_GIT_DIR
  logger.info("Pruning historical reports/news/rendered/*.png from .git...")
  subprocess.run(
      [
          "git-filter-repo",
          "--force",
          "--invert-paths",
          "--path-glob",
          "reports/news/rendered/*.png",
      ],
      cwd=repo_root,
      check=True,
  )
  # Restore latest PNGs to working tree so markdown previews keep rendering.
  restored_pub = stash_dir / "reports/news/rendered"
  if restored_pub.exists():
    dest = repo_root / "reports/news/rendered"
    dest.mkdir(parents=True, exist_ok=True)
    for png in restored_pub.glob("*.png"):
      shutil.copy2(png, dest / png.name)

  compact_repo("public (.git)", pub_git, repo_root)
  shutil.rmtree(stash_dir, ignore_errors=True)
  logger.info("History rewrite complete. Re-add origin remote if removed by "
              "git-filter-repo, commit restored latest PNGs, and push with "
              "'git push --force-with-lease origin main'.")
  return 0


def build_parser() -> argparse.ArgumentParser:
  """Constructs CLI argument parser for git maintenance subcommands."""
  parser = argparse.ArgumentParser(
      description="Git storage audit, compaction, and maintenance helper.")
  parser.add_argument(
      "--repo-root",
      default=str(PROJECT_ROOT),
      help="Path to repository root (defaults to project root).",
  )
  sub = parser.add_subparsers(dest="command", required=True)

  p_audit = sub.add_parser("audit", help="Read-only git storage audit.")
  p_audit.add_argument("--max-packs", type=int, default=DEFAULT_MAX_PACKS)
  p_audit.add_argument("--max-loose-mib",
                       type=float,
                       default=DEFAULT_MAX_LOOSE_MIB)
  p_audit.add_argument("--top-paths", type=int, default=0)
  p_audit.add_argument("--strict", action="store_true")
  p_audit.set_defaults(func=cmd_audit)

  p_cfg = sub.add_parser("configure", help="Apply repo-local git settings.")
  p_cfg.set_defaults(func=cmd_configure)

  p_cmp = sub.add_parser("compact", help="Non-destructive deep repack + gc.")
  p_cmp.add_argument("--window", type=int, default=DEFAULT_REPACK_WINDOW)
  p_cmp.add_argument("--depth", type=int, default=DEFAULT_REPACK_DEPTH)
  p_cmp.add_argument("--force", action="store_true")
  p_cmp.set_defaults(func=cmd_compact)

  p_chk = sub.add_parser("check", help="Fast threshold check for pipelines.")
  p_chk.add_argument("--max-packs", type=int, default=DEFAULT_MAX_PACKS)
  p_chk.add_argument("--max-loose-mib",
                     type=float,
                     default=DEFAULT_MAX_LOOSE_MIB)
  p_chk.add_argument("--auto-compact", action="store_true")
  p_chk.add_argument("--force", action="store_true")
  p_chk.set_defaults(func=cmd_check)

  p_bkp = sub.add_parser("backup", help="Archive .git & .private_git metadata.")
  p_bkp.add_argument(
      "--output-dir",
      default=str(PROJECT_ROOT.parent / "market-pipeline_backups"),
  )
  p_bkp.add_argument("--public-only", action="store_true")
  p_bkp.set_defaults(func=cmd_backup)

  p_prn = sub.add_parser(
      "prune-pngs",
      help="Opt-in history rewrite removing old rendered PNG blobs.",
  )
  p_prn.add_argument("--confirm-rewrite", action="store_true")
  p_prn.add_argument("--include-private", action="store_true")
  p_prn.add_argument("--force", action="store_true")
  p_prn.set_defaults(func=cmd_prune_pngs)

  return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
  """CLI entrypoint."""
  logging.basicConfig(
      level=logging.INFO,
      format="%(asctime)s - %(levelname)s - %(message)s",
  )
  parser = build_parser()
  args = parser.parse_args(argv)
  return int(args.func(args))


if __name__ == "__main__":
  sys.exit(main())
