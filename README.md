# PyGit: A Git Implementation in Python

A comprehensive, from-scratch implementation of Git in pure Python, demonstrating the architectural principles of Git as a content-addressable filesystem.

## Overview

This project implements the core plumbing commands and architecture of Git, revealing that Git is fundamentally:

1. **A content-addressable filesystem** - Objects are stored by the SHA-1 hash of their content
2. **A directed acyclic graph (DAG)** - Commits form a graph connected through parent pointers
3. **A binary storage system** - With careful attention to packing, alignment, and serialization formats

## Architecture

### Phase 1: Repository Foundation (`repository.py`)

The `Repository` class handles:
- Directory structure creation (`.git` initialization)
- Configuration file management (INI format)
- Safe path generation inside `.git`

```python
from pygit.repository import Repository

# Initialize a new repository
repo = Repository.create('/path/to/project')

# Find existing repository
repo = Repository.find('.')
```

### Phase 2: Object Database (`objects.py`)

Implements Git's four core object types:

#### Blob (Binary Large Object)
- Stores file content without metadata
- Deduplicates identical files across directories
- Example: Two identical `README.md` files share one blob

```python
from pygit.objects import Blob, object_write

blob = Blob(b'file content here')
sha = object_write(repo, blob)  # Returns: 'a1b2c3d4...'
```

#### Tree
- Represents directory structure
- Maps filenames to blob/tree SHAs
- Implements Git's special sorting (trailing slash quirk for directories)

```python
from pygit.objects import Tree

tree = Tree()
tree.add_item(0o100644, 'file.txt', 'blob_sha_here')
tree.add_item(0o040000, 'subdir', 'subtree_sha_here')
```

#### Commit
- Wraps a tree with metadata (author, message, timestamp)
- Contains parent commit SHAs (DAG links)
- Includes both author and committer information

```python
from pygit.objects import Commit, object_write

commit = Commit()
commit.tree = 'tree_sha_here'
commit.parents = ['parent_sha_here']
commit.author = ('John Doe', 'john@example.com', 1234567890, 0)
commit.committer = ('Jane Doe', 'jane@example.com', 1234567890, 0)
commit.message = 'Initial commit'
sha = object_write(repo, commit)
```

### Phase 3: Index (Staging Area) (`index.py`)

The Index implements the DIRC binary format (`.git/index`):

- **12-byte header**: Signature (DIRC), version, entry count
- **Variable-size entries**: Each ~62 bytes + path + padding
- **Binary timestamps**: Separate seconds and nanoseconds for mtime/ctime
- **8-byte alignment**: Padding ensures efficient 64-bit access
- **SHA-1 checksum**: Final 20 bytes verify file integrity

```python
from pygit.index import Index

index = Index(repo)
index.add('path/to/file.txt', blob_sha)  # Stage a file
index.write()  # Persist to disk
```

### Phase 4: Tree and Commit Logic (`tree_commit.py`)

High-level functions for workflow operations:

```python
from pygit.tree_commit import write_tree, commit_tree, resolve_head, set_head

# Create tree from current index
tree_sha = write_tree(repo)

# Create commit
commit_sha = commit_tree(repo, tree_sha, 'Commit message')

# Get current HEAD SHA
current = resolve_head(repo)

# Update HEAD
set_head(repo, commit_sha)
```

### Phase 5: Command-Line Interface (`cli.py`)

User-facing porcelain commands via argparse:

## Command Reference

### git init
Initialize a new repository:
```bash
python -m pygit init /path/to/project
```

### git add
Stage files for commit:
```bash
python -m pygit add file1.txt file2.txt
```

### git commit
Create a commit from staged files:
```bash
python -m pygit commit -m "Descriptive commit message"
```

### git log
Show commit history:
```bash
python -m pygit log
python -m pygit log --max-count 5  # Last 5 commits
```

### git ls-tree
List tree contents:
```bash
python -m pygit ls-tree                  # Current HEAD tree
python -m pygit ls-tree <tree_sha>       # Specific tree
```

### git cat-file
Show object contents:
```bash
python -m pygit cat-file -p <sha>        # Pretty-print
python -m pygit cat-file -t <sha>        # Show type
python -m pygit cat-file -s <sha>        # Show size
```

## Binary Format Details

### DIRC Index Format

```
Header (12 bytes):
  ┌─ Signature: "DIRC" (4 bytes)
  ├─ Version: 2 or 3 (4 bytes, big-endian)
  └─ Entry Count: N (4 bytes, big-endian)

Per-Entry (Variable size):
  ├─ ctime seconds (4 bytes)
  ├─ ctime nanoseconds (4 bytes)
  ├─ mtime seconds (4 bytes)
  ├─ mtime nanoseconds (4 bytes)
  ├─ dev (4 bytes)
  ├─ ino (4 bytes)
  ├─ mode (4 bytes) [100644, 100755, 040000, etc.]
  ├─ uid (4 bytes)
  ├─ gid (4 bytes)
  ├─ file size (4 bytes)
  ├─ SHA-1 (20 bytes)
  ├─ flags (2 bytes) [lower 12 bits = path length]
  ├─ path (variable, null-terminated)
  └─ padding (0-7 bytes to 8-byte boundary)

Checksum (20 bytes):
  └─ SHA-1 of entire file before this
```

### Object Header Format

All Git objects have a consistent header:
```
{type} {size}\0{content}
```

Example for a blob with content "hello":
```
blob 5\0hello
```

The SHA-1 hash is computed over (header + content), ensuring different object types produce different hashes even with identical data.

### Tree Entry Binary Format

Each tree entry is packed as:
```
{mode_octal} {name}\0{sha1_binary}
```

Example entry (file.txt with SHA...):
```
100644 file.txt\0[20 bytes of binary SHA]
```

**Critical sorting rule**: Directories are sorted as if their name ends with `/`, even though the slash isn't stored:
- `foo.c` (file) before `foo/` (directory) because `.` < `/`
- `foo` (file) before `foo/` (directory)

## Installation

```bash
cd /path/to/pygit
pip install -e .
```

Then use `pygit` command or `python -m pygit`:

```bash
pygit init my_project
cd my_project
pygit add file.txt
pygit commit -m "First commit"
pygit log
```

## Running Tests

```bash
python -m pytest pygit/tests/test_pygit.py -v
```

Or with unittest:

```bash
python -m unittest pygit.tests.test_pygit -v
```

## Key Implementation Decisions

### 1. SHA-1 Hashing with Proper Headers
All objects include a type-specific header before hashing to ensure hash uniqueness:
```python
# Correct - matches canonical Git
sha1(b'blob 5\0hello')

# Incorrect - would produce wrong hash
sha1(b'hello')
```

### 2. Tree Sorting with Trailing Slash Quirk
Directories are sorted as if they have a trailing slash:
```python
def sort_key(item):
    mode, name, sha = item
    if mode == 0o040000:  # Directory
        return (name + '/').encode()
    return name.encode()
```

### 3. Index Entry Padding
Entries must align to 8-byte boundaries:
```python
# Calculate padding needed
entry_length = 62 + len(path)  # 62 = fixed fields
padding = 8 - (entry_length % 8)
```

### 4. Object Sharding
Objects are stored in two-level directories to avoid filesystem performance issues:
```
.git/objects/
  ├── a9/
  │   ├── 06cb2a...
  │   └── 3f2d1c...
  └── b1/
      └── 4e5f3a...
```

## Limitations and Future Work

### Current Limitations
- No packfile support (uses loose objects only)
- No remote operations (no push/pull)
- No branching commands (only references)
- No merge conflict resolution
- No delta compression
- No stashing or rebasing

### Future Enhancements
- **Packfiles**: Implement `.pack` and `.idx` files for efficient storage
- **Remote operations**: `git clone`, `git push`, `git pull`
- **Branching**: `git branch`, `git checkout`, `git merge`
- **Advanced features**: `git rebase`, `git stash`, `git tag`
- **Performance**: Delta compression, parallel hashing
- **Validation**: Reference integrity checks, fsck

## Architecture Diagram

```
User Input (CLI)
       ↓
┌──────────────────┐
│  Porcelain       │  git add, commit, log, etc.
│  (cli.py)        │
└────────┬─────────┘
         ↓
┌──────────────────┐
│  Plumbing        │  write_tree, commit_tree
│  (tree_commit.py)│
└────────┬─────────┘
         ↓
   ┌─────┴─────┐
   ↓           ↓
┌──────────┐  ┌──────────┐
│  Index   │  │  Objects │  Blobs, Trees, Commits
│  (DIRC)  │  │ database │
└──────────┘  └──────────┘
   ↓              ↓
Filesystem:  .git/index  .git/objects/{xx}/{yy...}
```

## References

### Git Internals
- [Git Book - Git Internals](https://git-scm.com/book/en/v2/Git-Internals-Plumbing-and-Porcelain)
- [Git Index Format](https://git-scm.com/docs/index-format)
- [Git Object Format](https://git-scm.com/docs/git-objects)

### Theory
- [Merkle Trees](https://en.wikipedia.org/wiki/Merkle_tree)
- [Directed Acyclic Graphs](https://en.wikipedia.org/wiki/Directed_acyclic_graph)
- [Content Addressable Storage](https://en.wikipedia.org/wiki/Content-addressable_storage)

## License

This project is for educational purposes. Git is licensed under the GPLv2.

## Contributing

Contributions welcome! Areas for contribution:
- Packfile implementation
- Performance optimizations
- Additional commands
- Cross-platform testing
- Documentation improvements

---

**Note**: This is an educational implementation. For production use, continue using the canonical [Git](https://git-scm.com/) implementation written in C.
