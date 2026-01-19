"""
Tree and Commit logic: Creating trees and commits from the index.
Phase 4: Tree and Commit Logic
"""

import os
import time
from pathlib import Path
from typing import Optional, Dict
from .objects import Tree, Commit, Blob, object_write, object_read
from .index import Index


def write_tree(repo, index: Optional[Index] = None, base_path: str = '') -> str:
    """
    Create a tree object from the current index.
    
    This recursively traverses the index entries and creates Tree objects
    that match the directory structure.
    
    Args:
        repo: Repository object
        index: Index object (if None, will be created)
        base_path: Base path for recursive calls
        
    Returns:
        SHA-1 hash of the root tree
    """
    if index is None:
        index = Index(repo)

    # Group entries by their immediate directory
    entries_by_dir: Dict[str, list] = {}

    for path, entry in index.entries.items():
        # Get the part of the path relative to base_path
        if base_path:
            if not path.startswith(base_path + '/'):
                continue
            rel_path = path[len(base_path) + 1:]
        else:
            rel_path = path

        # Split into parts
        parts = rel_path.split('/')

        if len(parts) == 1:
            # This is an entry at the current level
            if '' not in entries_by_dir:
                entries_by_dir[''] = []
            entries_by_dir[''].append((entry, path))
        else:
            # This is in a subdirectory
            subdir = parts[0]
            if subdir not in entries_by_dir:
                entries_by_dir[subdir] = []
            entries_by_dir[subdir].append((entry, path))

    # Create the tree for this level
    tree = Tree()

    # Add direct entries
    if '' in entries_by_dir:
        for entry, full_path in entries_by_dir['']:
            tree.add_item(entry.mode, Path(entry.path).name, entry.sha)

    # Recursively create subtrees
    for subdir in sorted(entries_by_dir.keys()):
        if subdir == '':
            continue

        # Calculate the base path for the subtree
        if base_path:
            sub_base = f'{base_path}/{subdir}'
        else:
            sub_base = subdir

        # Recursively write the subtree
        subtree_sha = write_tree(repo, index, sub_base)

        # Add it to the current tree
        tree.add_item(0o040000, subdir, subtree_sha)

    # Write this tree to the object database
    return object_write(repo, tree)


def commit_tree(
    repo,
    tree_sha: str,
    message: str,
    parent: Optional[str] = None,
    author_name: Optional[str] = None,
    author_email: Optional[str] = None,
    committer_name: Optional[str] = None,
    committer_email: Optional[str] = None
) -> str:
    """
    Create a commit object.
    
    Args:
        repo: Repository object
        tree_sha: SHA-1 of the tree object
        message: Commit message
        parent: SHA-1 of parent commit (optional for initial commit)
        author_name: Author name (defaults to config or system)
        author_email: Author email (defaults to config or system)
        committer_name: Committer name (defaults to author_name)
        committer_email: Committer email (defaults to author_email)
        
    Returns:
        SHA-1 hash of the new commit
    """
    # Get commit metadata
    if not author_name:
        config = repo.read_config()
        author_name = config.get('user', 'name', fallback='Unknown')

    if not author_email:
        config = repo.read_config()
        author_email = config.get('user', 'email', fallback='unknown@example.com')

    if not committer_name:
        committer_name = author_name

    if not committer_email:
        committer_email = author_email

    # Get current time and timezone
    now = int(time.time())
    tz_offset = _get_timezone_offset()

    # Create commit object
    commit = Commit()
    commit.tree = tree_sha

    if parent:
        commit.parents = [parent]

    commit.author = (author_name, author_email, now, tz_offset)
    commit.committer = (committer_name, committer_email, now, tz_offset)
    commit.message = message

    # Write to object database
    return object_write(repo, commit)


def ref_create(repo, ref_path: str, sha: str) -> None:
    """
    Create or update a reference.
    
    Args:
        repo: Repository object
        ref_path: Path to the reference (e.g., 'refs/heads/master')
        sha: SHA-1 to point to
    """
    path = repo.repo_file(ref_path, mkdir=True)
    path.write_text(sha + '\n')


def resolve_head(repo) -> Optional[str]:
    """
    Get the current HEAD SHA.
    
    Args:
        repo: Repository object
        
    Returns:
        SHA-1 of the current HEAD, or None if HEAD is unborn
    """
    head_path = repo.repo_file('HEAD')
    content = head_path.read_text().strip()

    if content.startswith('ref: '):
        # Symbolic reference
        ref_path = content[5:]
        ref_file = repo.repo_file(ref_path)

        if ref_file.exists():
            return ref_file.read_text().strip()
        else:
            return None  # Unborn branch
    else:
        # Direct SHA
        return content


def set_head(repo, sha: str) -> None:
    """
    Set HEAD to point to a commit.
    
    Args:
        repo: Repository object
        sha: SHA-1 to point to
    """
    # Get the current HEAD reference
    head_path = repo.repo_file('HEAD')
    content = head_path.read_text().strip()

    if content.startswith('ref: '):
        # Update the referenced branch
        ref_path = content[5:]
        ref_create(repo, ref_path, sha)
    else:
        # Direct SHA update (detached HEAD)
        head_path.write_text(sha + '\n')


def is_index_clean(repo) -> bool:
    """
    Check if the index matches the working directory.
    
    Args:
        repo: Repository object
        
    Returns:
        True if all indexed files are clean (unchanged)
    """
    index = Index(repo)

    for path, entry in index.entries.items():
        full_path = repo.worktree / path

        # File must exist
        if not full_path.exists():
            return False

        # File size must match
        stat = os.lstat(full_path)
        if stat.st_size != entry.size:
            return False

        # Modification time must match (naive check)
        if int(stat.st_mtime) != entry.mtime[0]:
            return False

    return True


def _get_timezone_offset() -> int:
    """
    Get the current timezone offset in seconds.
    
    Returns:
        Timezone offset in seconds (positive for east of UTC)
    """
    import time
    if time.daylight:
        offset = -time.altzone
    else:
        offset = -time.timezone
    return offset
