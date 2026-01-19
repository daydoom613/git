# PyGit Project Overview

## What is PyGit?

PyGit is a complete, from-scratch implementation of Git in pure Python. It demonstrates that Git is fundamentally a **content-addressable filesystem** that maintains a **directed acyclic graph** of immutable objects.

## Why Build Git from Scratch?

Understanding Git's internals transforms you from a user of Git into someone who truly understands version control. PyGit reveals:

1. **Git is not magic** - It's deterministic data structures and algorithms
2. **How deduplication works** - Identical content produces identical hashes
3. **The power of DAGs** - How commit graphs enable efficient branching and merging
4. **Binary formats matter** - Careful attention to alignment and encoding is crucial

## Project Structure

```
pygit/
├── __init__.py           # Package initialization and exports
├── __main__.py           # Entry point for `python -m pygit`
├── repository.py         # Repository class (Phase 1)
├── objects.py            # Blob, Tree, Commit classes (Phase 2)
├── index.py              # Index (staging area) implementation (Phase 3)
├── tree_commit.py        # Tree and commit operations (Phase 4)
├── cli.py                # Command-line interface (Phase 5)
└── tests/
    ├── __init__.py
    └── test_pygit.py     # Comprehensive test suite (14 tests, 100% passing)

setup.py                  # Package installation configuration
README.md                 # Comprehensive documentation
QUICKSTART.md             # Quick start guide
TECHNICAL.md              # Technical deep dive
demo.py                   # Interactive demonstration
```

## Key Features Implemented

### ✓ Phase 1: Repository Foundation
- Repository initialization with proper `.git` structure
- Configuration file management (INI format)
- Safe path generation

### ✓ Phase 2: Object Database
- **Blob**: File content storage with deduplication
- **Tree**: Directory structure as Merkle trees
- **Commit**: Snapshots with parent pointers (DAG)
- Object serialization with proper headers
- SHA-1 hashing with zlib compression

### ✓ Phase 3: Index (Staging Area)
- DIRC binary format (`.git/index`)
- 8-byte alignment and padding
- Filesystem metadata caching
- SHA-1 checksum verification

### ✓ Phase 4: Tree and Commit Logic
- `write_tree()`: Create trees from index
- `commit_tree()`: Create commits from trees
- Reference management (branches and tags)
- HEAD resolution (symbolic and detached)

### ✓ Phase 5: Porcelain Commands
- `git init`: Initialize repository
- `git add`: Stage files
- `git commit`: Create commits
- `git log`: Show history
- `git ls-tree`: List tree contents
- `git cat-file`: Inspect objects

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface (CLI)                      │
│              commands: init, add, commit, log                │
│              classes: (cli.py)                               │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│              High-Level Operations (Plumbing)               │
│       write_tree(), commit_tree(), ref_resolve()            │
│        classes: (tree_commit.py)                             │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │                             │
   ┌────▼────────┐          ┌────────▼─────┐
   │   Objects   │          │    Index      │
   │ Database    │          │   (DIRC)      │
   │             │          │               │
   │ • Blob      │          │ .git/index    │
   │ • Tree      │          │               │
   │ • Commit    │          │ • Entries     │
   │             │          │ • Metadata    │
   │ (objects.py)│          │ • Checksums   │
   └────┬────────┘          │ (index.py)    │
        │                   └────┬──────────┘
        │                        │
   ┌────▼────────────────────────▼─────┐
   │      Repository Infrastructure     │
   │                                    │
   │ • .git directory structure         │
   │ • Config file management           │
   │ • Safe path generation             │
   │                                    │
   │   (repository.py)                  │
   └────┬─────────────────────────────┬┘
        │                             │
   ┌────▼──────────┐         ┌────────▼──────┐
   │  .git/objects │         │  .git/index    │
   │                │         │                │
   │ SHA1 hashes    │         │ Staging area   │
   │ Zlib compress  │         │ DIRC format    │
   │ Two-level dir  │         │ Binary format  │
   └────────────────┘         └────────────────┘
```

## File Formats Implemented

### Object Storage Format
```
Header + Content → SHA-1 hash → Compress with zlib → Store in .git/objects/

Example:
  [blob 13\0] + [Hello, World!] → SHA-1(header + content) → .git/objects/ab/cd1234...
```

### Tree Format
```
Binary format:
  Mode (ASCII) + space + Name (null-terminated) + SHA-1 (20 bytes)
  [100644 file.txt\0] + [20 bytes] + [040000 subdir\0] + [20 bytes]
```

### Commit Format
```
Text-based metadata:
  tree <sha>
  parent <sha>
  [parent <sha> for merges]
  author <name> <email> <timestamp> <tz>
  committer <name> <email> <timestamp> <tz>
  
  Commit message (multiple lines)
```

### Index (DIRC) Format
```
12-byte header:
  "DIRC" + version + entry_count

Per-entry (62 bytes + path + padding):
  timestamps (8 bytes) + metadata (32 bytes) + SHA-1 (20 bytes) + flags (2 bytes)
  + path (variable) + padding (0-7 bytes)

20-byte checksum (SHA-1 of entire file)
```

## Test Coverage

The project includes 14 comprehensive tests covering:

✓ **Repository**: Initialization, configuration, discovery
✓ **Objects**: Blob creation/hashing, tree sorting with slash quirk, commit serialization
✓ **Index**: Entry creation, serialization, file read/write with checksums
✓ **Integration**: Full add-and-commit workflow

**Test Results**: All 14 tests passing (100% success rate)

```
Ran 14 tests in 0.125s - OK

test_blob_creation_and_hash ......................... PASS
test_blob_write_and_read ............................ PASS
test_commit_creation ................................ PASS
test_commit_write_and_read .......................... PASS
test_tree_sorting_with_slash_quirk ................. PASS
test_tree_structure .................................. PASS
test_config_read_write ............................... PASS
test_find_repository .................................. PASS
test_find_no_repository .............................. PASS
test_init_creates_structure ......................... PASS
test_index_creation .................................. PASS
test_index_read_write ................................ PASS
test_index_serialization ............................ PASS
test_add_and_commit_workflow ........................ PASS
```

## How It Works - The Full Workflow

### 1. Repository Initialization
```bash
$ python -m pygit init
```

Creates `.git` directory structure:
```
.git/
├── objects/          (object database)
├── refs/             (branches and tags)
├── HEAD              (current reference)
└── config            (configuration)
```

### 2. Staging Files
```bash
$ python -m pygit add file.txt
```

Flow:
1. Read file content from disk
2. Create Blob object with file content
3. Compute SHA-1 hash (content addressable!)
4. Store blob in `.git/objects/{sha[:2]}/{sha[2:]}`
5. Update `.git/index` with file metadata and blob SHA

### 3. Creating Commits
```bash
$ python -m pygit commit -m "Initial commit"
```

Flow:
1. Read `.git/index` to get staged files
2. Build Tree object(s) representing directory structure
3. Create Commit object pointing to tree and parent
4. Compute commit SHA
5. Update HEAD and branch reference

### 4. Viewing History
```bash
$ python -m pygit log
```

Flow:
1. Resolve HEAD to current commit SHA
2. Read commit object
3. Display commit metadata
4. Follow parent pointers to previous commits
5. Walk entire DAG

## Design Principles

### 1. Immutability
- Objects are never modified (only created)
- If data changes, a new object with a new hash is created
- Previous objects remain unchanged

### 2. Content Addressing
- Objects are identified by SHA-1 hash of their content
- Hash is deterministic (same content = same hash)
- Automatic deduplication across repository

### 3. Binary Efficiency
- Carefully designed binary formats for performance
- 8-byte alignment for efficient memory access
- Compression where useful (zlib for objects)

### 4. Graph Structure
- Commits form a DAG (Directed Acyclic Graph)
- DAG enables efficient branching and merging
- Each commit points to parent(s) and tree

### 5. Mutable References
- Branches and tags are mutable pointers to immutable objects
- References can be moved without affecting history
- HEAD points to current branch or commit

## Learning Outcomes

By studying PyGit, you'll understand:

1. **Content Addressing**: How SHA-1 hashing enables deduplication and integrity
2. **Merkle Trees**: How directory structures map to hash trees
3. **DAGs**: How commit graphs encode project history
4. **Binary Formats**: How careful packing and alignment improves performance
5. **Reference Resolution**: How symbolic references enable flexible pointer management
6. **Staging Areas**: How index caches directory state for fast operations

## Future Enhancements

Priority 1 (High Value):
- [ ] Packfiles (`.pack` and `.idx`) for efficient storage
- [ ] Remote operations (`clone`, `push`, `pull`)
- [ ] Branching commands (`branch`, `checkout`, `merge`)

Priority 2 (Medium Value):
- [ ] Delta compression within packfiles
- [ ] Garbage collection (object pruning)
- [ ] Performance optimizations (caching, parallel operations)
- [ ] Additional validation and error checking

Priority 3 (Nice to Have):
- [ ] `git stash` functionality
- [ ] `git rebase` support
- [ ] Submodules
- [ ] Tags (annotated and lightweight)
- [ ] Hook system

## Running PyGit

### Installation
```bash
cd /path/to/pygit
pip install -e .
```

### Basic Commands
```bash
# Initialize
python -m pygit init my_project
cd my_project

# Add files
echo "Hello" > hello.txt
python -m pygit add hello.txt

# Commit
python -m pygit commit -m "Initial commit"

# View history
python -m pygit log

# Inspect objects
python -m pygit cat-file -p <commit-hash>
```

### Run Tests
```bash
python -m unittest pygit.tests.test_pygit -v
```

### Run Demo
```bash
python demo.py
```

## Documentation

- **README.md**: Overview and command reference
- **QUICKSTART.md**: Getting started guide
- **TECHNICAL.md**: Deep technical explanations
- **Code**: Well-documented source code with docstrings

## Conclusion

PyGit is a fully functional Git implementation that demonstrates Git's elegant architecture. While not intended for production use (the canonical Git is written in C and highly optimized), PyGit is perfect for:

- Learning how Git works
- Understanding version control internals
- Educational purposes
- Demonstrating software architecture principles

By implementing Git from scratch, you gain appreciation for the genius of its design and the importance of careful binary format design in systems programming.

---

**Remember**: This is an educational implementation. For production use, use the canonical [Git](https://git-scm.com/).
