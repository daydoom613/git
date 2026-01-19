"""
Command line interface (porcelain): User-facing Git commands.
Phase 5: CLI Interface
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

from .repository import Repository
from .objects import object_read, object_find, Blob
from .index import Index
from .tree_commit import write_tree, commit_tree, ref_create, resolve_head, set_head


def cmd_init(args) -> None:
    """Initialize a new repository: git init"""
    repo = Repository.create(args.path or '.', force=args.force)
    print(f"Initialized empty Git repository in {repo.gitdir}")


def cmd_add(args) -> None:
    """Stage files for commit: git add"""
    repo = Repository.find()
    index = Index(repo)

    for path in args.files:
        # Resolve the path
        full_path = repo.worktree / path

        if not full_path.exists():
            print(f"fatal: pathspec '{path}' did not match any files", file=sys.stderr)
            sys.exit(1)

        # Get relative path
        try:
            rel_path = full_path.relative_to(repo.worktree).as_posix()
        except ValueError:
            print(f"fatal: '{path}' is outside the repository", file=sys.stderr)
            sys.exit(1)

        # Read file and create blob
        with open(full_path, 'rb') as f:
            file_content = f.read()

        blob = Blob(file_content)
        from .objects import object_write
        blob_sha = object_write(repo, blob)

        # Add to index
        index.add(rel_path, blob_sha)

    # Write updated index
    index.write()
    print(f"Added {len(args.files)} file(s) to the index")


def cmd_commit(args) -> None:
    """Create a commit: git commit"""
    repo = Repository.find()

    # Check if index is empty
    index = Index(repo)
    if not index.entries:
        print("nothing to commit, working tree clean", file=sys.stderr)
        return

    # Create tree from index
    tree_sha = write_tree(repo, index)

    # Get parent commit if it exists
    parent_sha = resolve_head(repo)

    # Create commit
    commit_sha = commit_tree(repo, tree_sha, args.message, parent=parent_sha)

    # Update HEAD
    set_head(repo, commit_sha)

    # Update branch reference
    head_path = repo.repo_file('HEAD')
    head_content = head_path.read_text().strip()

    if head_content.startswith('ref: '):
        ref_path = head_content[5:]
        ref_create(repo, ref_path, commit_sha)

    print(f"[master {commit_sha[:7]}] {args.message}")


def cmd_log(args) -> None:
    """Show commit history: git log"""
    repo = Repository.find()

    # Start from HEAD
    current_sha = resolve_head(repo)

    if current_sha is None:
        print("fatal: your current branch has no commits yet", file=sys.stderr)
        return

    # Walk the commit graph
    seen = set()
    commit_count = 0
    max_commits = args.max_count or float('inf')

    def walk_commits(sha: str):
        nonlocal commit_count

        if commit_count >= max_commits:
            return

        if sha in seen:
            return

        seen.add(sha)

        # Read commit object
        commit_obj = object_read(repo, sha)

        # Print commit info
        print(f"commit {sha}")
        if commit_obj.author:
            name, email, timestamp, tz = commit_obj.author
            from datetime import datetime
            date = datetime.fromtimestamp(timestamp)
            print(f"Author: {name} <{email}>")
            print(f"Date:   {date}")

        print()
        print(f"    {commit_obj.message}")
        print()

        commit_count += 1

        # Walk parents
        for parent_sha in commit_obj.parents:
            walk_commits(parent_sha)

    walk_commits(current_sha)


def cmd_ls_tree(args) -> None:
    """List tree contents: git ls-tree"""
    repo = Repository.find()

    # Get tree
    if args.tree:
        tree_sha = object_find(repo, args.tree)
    else:
        # Use HEAD tree
        head_sha = resolve_head(repo)
        if head_sha is None:
            print("fatal: your current branch has no commits yet", file=sys.stderr)
            return
        commit_obj = object_read(repo, head_sha)
        tree_sha = commit_obj.tree

    tree_obj = object_read(repo, tree_sha)

    for mode, name, sha in tree_obj.items:
        mode_str = f'{mode:o}'
        if mode == 0o040000:
            obj_type = 'tree'
        else:
            obj_type = 'blob'
        print(f'{mode_str:>6} {obj_type:>6} {sha:>40}  {name}')


def cmd_cat_file(args) -> None:
    """Show object contents: git cat-file"""
    repo = Repository.find()

    # Find object
    obj_sha = object_find(repo, args.object)
    obj = object_read(repo, obj_sha)

    if args.type:
        print(obj.type)
    elif args.size:
        print(len(obj.serialize()))
    elif args.pretty:
        # Pretty-print
        print(f'Type: {obj.type}')
        print(f'SHA:  {obj_sha}')
        if hasattr(obj, 'tree'):
            print(f'Tree: {obj.tree}')
        if hasattr(obj, 'parents'):
            for p in obj.parents:
                print(f'Parent: {p}')
        if hasattr(obj, 'author'):
            print(f'Author: {obj.author}')
        print()
        print(obj.message if hasattr(obj, 'message') else obj.serialize()[:100].decode(errors='ignore'))
    else:
        # Print raw data
        if isinstance(obj, Blob):
            sys.stdout.buffer.write(obj.serialize())
        else:
            print(obj.serialize().decode())


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(description='A Git implementation in Python')

    subparsers = parser.add_subparsers(title='Commands', dest='command', help='Git command')

    # init command
    init_parser = subparsers.add_parser('init', help='Initialize a new repository')
    init_parser.add_argument('path', nargs='?', default='.', help='Directory to initialize')
    init_parser.add_argument('-q', '--quiet', action='store_true', help='Be quiet')
    init_parser.add_argument('--bare', action='store_true', help='Create a bare repository')
    init_parser.add_argument('--force', '-f', action='store_true', help='Reinitialize repository')
    init_parser.set_defaults(func=cmd_init)

    # add command
    add_parser = subparsers.add_parser('add', help='Stage files for commit')
    add_parser.add_argument('files', nargs='+', help='Files to add')
    add_parser.add_argument('-A', '--all', action='store_true', help='Add all changes')
    add_parser.set_defaults(func=cmd_add)

    # commit command
    commit_parser = subparsers.add_parser('commit', help='Create a commit')
    commit_parser.add_argument('-m', '--message', required=True, help='Commit message')
    commit_parser.add_argument('-a', '--all', action='store_true', help='Commit all tracked files')
    commit_parser.set_defaults(func=cmd_commit)

    # log command
    log_parser = subparsers.add_parser('log', help='Show commit history')
    log_parser.add_argument('commit', nargs='?', default='HEAD', help='Starting commit')
    log_parser.add_argument('--max-count', '-n', type=int, help='Limit number of commits')
    log_parser.add_argument('--oneline', action='store_true', help='Show concise output')
    log_parser.set_defaults(func=cmd_log)

    # ls-tree command
    tree_parser = subparsers.add_parser('ls-tree', help='List tree contents')
    tree_parser.add_argument('tree', nargs='?', help='Tree to list (default: HEAD tree)')
    tree_parser.set_defaults(func=cmd_ls_tree)

    # cat-file command
    cat_parser = subparsers.add_parser('cat-file', help='Show object contents')
    cat_parser.add_argument('object', help='Object to show')
    cat_parser.add_argument('-p', '--pretty', action='store_true', help='Pretty-print')
    cat_parser.add_argument('-t', '--type', action='store_true', help='Show type only')
    cat_parser.add_argument('-s', '--size', action='store_true', help='Show size only')
    cat_parser.set_defaults(func=cmd_cat_file)

    return parser


def main() -> None:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except Exception as e:
        print(f'fatal: {e}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
