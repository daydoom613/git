# PyGit Quick Start Guide

## Installation

### From Source

```bash
git clone <repository>
cd pygit
pip install -e .
```

### Verify Installation

```bash
python -m pygit --help
```

## Basic Usage

### Initialize a Repository

```bash
mkdir my_project
cd my_project
python -m pygit init
```

This creates a `.git` directory with the required structure.

### Add Files to Staging Area

Create or modify files:

```bash
echo "Hello, World!" > hello.txt
echo "print('Hello')" > hello.py
```

Stage them:

```bash
python -m pygit add hello.txt hello.py
```

### View Staged Files

```bash
python -m pygit cat-file -p HEAD  # Show current tree (if commits exist)
```

### Create a Commit

```bash
python -m pygit commit -m "Initial commit"
```

### View Commit History

```bash
python -m pygit log
```

### Inspect Objects

Show a commit:
```bash
python -m pygit cat-file -p <commit-hash>
```

Show a tree:
```bash
python -m pygit ls-tree <tree-hash>
```

Get object type:
```bash
python -m pygit cat-file -t <object-hash>
```

Get object size:
```bash
python -m pygit cat-file -s <object-hash>
```

## Command Reference

### git init

Initialize a new repository.

```bash
python -m pygit init [<path>]
```

Options:
- `<path>`: Directory to initialize (default: current directory)
- `--force`: Reinitialize existing repository

### git add

Stage files for commit.

```bash
python -m pygit add <file1> [<file2> ...]
```

Stages one or more files to the index.

### git commit

Create a commit from staged files.

```bash
python -m pygit commit -m "<message>"
```

Options:
- `-m, --message`: Commit message (required)
- `-a, --all`: Stage all changes before committing

### git log

Show commit history.

```bash
python -m pygit log [<commit>] [--max-count <n>]
```

Options:
- `<commit>`: Starting commit (default: HEAD)
- `-n, --max-count`: Limit number of commits

### git ls-tree

Show tree contents.

```bash
python -m pygit ls-tree [<tree-hash>]
```

Shows the contents of a tree object. If no tree is specified, shows HEAD's tree.

### git cat-file

Show object contents.

```bash
python -m pygit cat-file <object-hash> [options]
```

Options:
- `-p, --pretty`: Pretty-print object
- `-t, --type`: Show object type only
- `-s, --size`: Show object size only

## Example Workflow

```bash
# Set up a project
mkdir my_project
cd my_project
python -m pygit init

# Create files
echo "# My Project" > README.md
echo "def hello():" > app.py
echo "    print('Hello')" >> app.py

# Stage and commit
python -m pygit add README.md app.py
python -m pygit commit -m "Initial project setup"

# View history
python -m pygit log

# Modify a file
echo "## Features" >> README.md
echo "- Fast" >> README.md

# Stage and commit again
python -m pygit add README.md
python -m pygit commit -m "Add features section"

# View full history
python -m pygit log

# Inspect a commit
python -m pygit cat-file -p <commit-hash>

# See what files were in a tree
python -m pygit ls-tree <tree-hash>
```

## Understanding PyGit Output

### cat-file Output

Pretty-print a blob (file content):
```
$ python -m pygit cat-file -p <blob-hash>
Hello, World!
```

Pretty-print a tree:
```
$ python -m pygit ls-tree <tree-hash>
100644 blob a1b2c3d4e5f6...  README.md
100755 blob b5c6d7e8f9a0...  script.sh
040000 tree  c9d0e1f2a3b4...  subdir
```

Pretty-print a commit:
```
$ python -m pygit cat-file -p <commit-hash>
tree a1b2c3d4e5f6...
parent p1p2p3p4p5p6...
author John Doe <john@example.com> 1234567890 +0000
committer Jane Doe <jane@example.com> 1234567890 +0000

Initial commit: Add project files
```

### log Output

```
$ python -m pygit log
commit a1b2c3d4e5f6...
Author: John Doe <john@example.com>
Date:   2024-01-20 10:30:45.123456

    Add features to README

commit x9y8z7w6v5u4...
Author: John Doe <john@example.com>
Date:   2024-01-20 10:29:30.654321

    Initial commit
```

## Troubleshooting

### "No git repository found"

You're not in a PyGit repository directory. Run `git init` first or navigate to a directory containing a `.git` folder.

```bash
python -m pygit init  # Create repository in current directory
```

### "Object not found"

The specified SHA-1 doesn't exist in the repository. Check the commit hash:

```bash
python -m pygit log  # See valid commit hashes
```

### Index file errors

Delete `.git/index` and re-add files:

```bash
rm .git/index  # On Unix
del .git\index # On Windows
python -m pygit add .  # Re-add all files
```

## Development

### Run Tests

```bash
python -m unittest pygit.tests.test_pygit -v
```

### Run Demo

```bash
python demo.py
```

This creates a temporary repository and demonstrates all major PyGit features.

## Compatibility

PyGit creates repositories that are compatible with the canonical Git implementation. You can:

- Initialize with PyGit, clone with Git
- Initialize with Git, use PyGit to add/commit
- Mix Git and PyGit commands on the same repository

**Note**: PyGit implements basic plumbing commands. Advanced features like merge, rebase, and push are not yet implemented.

## Limitations

- No network operations (push/pull/fetch)
- No branching commands (checkout/branch)
- No merge/rebase
- No stashing
- Loose objects only (no packfiles)
- No remote tracking branches

## Next Steps

1. Read [README.md](README.md) for architecture overview
2. Read [TECHNICAL.md](TECHNICAL.md) for implementation details
3. Explore [pygit/objects.py](pygit/objects.py) to understand object storage
4. Explore [pygit/index.py](pygit/index.py) to understand staging area
5. Run `demo.py` to see it in action

## Learning Resources

- [The Git Parable](https://tom.preston-werner.com/2009/05/19/the-git-parable.html) - Understand Git's core concepts
- [Git Internals - Scott Chacon](https://git-scm.com/book/en/v2/Git-Internals-Plumbing-and-Porcelain) - Deep dive
- [Git Documentation](https://git-scm.com/docs) - Official reference
