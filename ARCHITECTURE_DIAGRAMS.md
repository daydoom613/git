# PyGit Architecture Visualization

## Overall System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          USER INTERFACE                             │
│                  pygit init, add, commit, log                       │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                    PORCELAIN COMMANDS (cli.py)                      │
│  ┌──────────────┬──────────────┬──────────────┬────────────────┐    │
│  │   init()     │    add()     │  commit()    │  log(), etc    │    │
│  └──────────────┴──────────────┴──────────────┴────────────────┘    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│              HIGH-LEVEL PLUMBING (tree_commit.py)                   │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  write_tree()    commit_tree()    ref_create()              │    │
│  │  resolve_head()  set_head()       is_index_clean()          │    │
│  └─────────────────────────────────────────────────────────────┘    │
└──────────────┬──────────────────────────────────┬───────────────────┘
               │                                  │
     ┌─────────▼──────────────┐      ┌───────────▼────────────┐
     │   Object Database      │      │    Index (DIRC)        │
     │    (objects.py)        │      │     (index.py)         │
     └─────────┬──────────────┘      └───────────┬────────────┘
               │                                  │
     ┌─────────▼──────────────────────────────────▼────────────┐
     │            Repository Infrastructure                    │
     │             (repository.py)                             │
     │  • Directory structure                                  │
     │  • Configuration management                             │
     │  • Safe path generation                                 │
     └─────────┬──────────────────────────────────┬────────────┘
               │                                  │
    ┌──────────▼───────────────┐        ┌────────▼──────────┐
    │  .git/objects/           │        │  .git/index       │
    │  Content-addressable     │        │  Staging area     │
    │  object store            │        │  DIRC format      │
    │  SHA-1 → compressed data │        │  Binary cache     │
    └──────────────────────────┘        └───────────────────┘
```

## Data Flow for git add

```
User Command: python -m pygit add file.txt

┌─────────────────────────────────┐
│ Filesystem                      │
│ file.txt (on disk)              │
└────────────┬────────────────────┘
             │
             ▼
┌─────────────────────────────────┐
│ Read File Content               │
│ (open & read bytes)             │
└────────────┬────────────────────┘
             │
             ▼
┌─────────────────────────────────┐
│ Create Blob Object              │
│ class Blob(data=bytes)          │
└────────────┬────────────────────┘
             │
             ▼
┌─────────────────────────────────┐
│ Compute SHA-1 Hash              │
│ header + content → SHA-1        │
│ Example: a1b2c3d4...            │
└────────────┬────────────────────┘
             │
             ├─────────────────────────────────┐
             │                                 │
             ▼                                 ▼
    ┌────────────────────┐      ┌──────────────────────────┐
    │ Store in Objects   │      │ Update Index Entry       │
    │ DB (loose object)  │      │ path → blob SHA          │
    │ .git/objects/a1/   │      │ metadata (mtime, size)   │
    │ b2c3d4...          │      │                          │
    └────────────────────┘      └──────────────┬───────────┘
                                               │
                                               ▼
                                    ┌──────────────────────────┐
                                    │ Write to .git/index      │
                                    │ (DIRC format)            │
                                    │ Append checksum          │
                                    └──────────────────────────┘
                                               │
                                               ▼
                                    ┌──────────────────────────┐
                                    │ File Staged!             │
                                    │ Ready for commit         │
                                    └──────────────────────────┘
```

## Data Flow for git commit

```
User Command: python -m pygit commit -m "Message"

┌──────────────────────────────┐
│ Read .git/index              │
│ Get all staged files         │
└────────────┬─────────────────┘
             │
             ▼
┌──────────────────────────────┐
│ Build Tree from Index        │
│ (Recursive, builds Merkle)   │
│                              │
│ Index entries:               │
│  file.txt   → blob a1b2c3    │
│  src/main.py → blob d4e5f6   │
│                              │
│ Becomes:                     │
│  Tree root:                  │
│  ├─ file.txt   → a1b2c3      │
│  └─ src/ (tree x9y8z7)       │
│     └─ main.py → d4e5f6      │
└────────────┬─────────────────┘
             │
             ▼
┌──────────────────────────────┐
│ Create Commit Object         │
│ commit = Commit()            │
│ commit.tree = tree_sha       │
│ commit.parent = HEAD SHA     │
│ commit.author = metadata     │
│ commit.message = "Message"   │
└────────────┬─────────────────┘
             │
             ▼
┌──────────────────────────────┐
│ Compute Commit SHA           │
│ hash of serialized commit    │
│ Example: 5a6b7c8d...         │
└────────────┬─────────────────┘
             │
             ├──────────────────────────────┐
             │                              │
             ▼                              ▼
    ┌──────────────────────┐    ┌──────────────────────┐
    │ Store Commit in      │    │ Update HEAD          │
    │ Objects DB           │    │ (update branch ref)  │
    │ .git/objects/5a/     │    │ .git/refs/heads/     │
    │ 6b7c8d...            │    │ master → 5a6b7c8d    │
    └──────────────────────┘    └──────────────────────┘
                                               │
                                               ▼
                                    ┌──────────────────────┐
                                    │ Commit Created!      │
                                    │ Index remains ready  │
                                    │ for next commit      │
                                    └──────────────────────┘
```

## Git Object Graph (DAG)

```
Initial State:
  HEAD → refs/heads/master (non-existent, "unborn")
  .git/index (empty)

After 1st commit:
  Commit: c1 (tree: t1, parents: [])
  HEAD → refs/heads/master → c1

After 2nd commit:
  Commit: c2 (tree: t2, parents: [c1])
  HEAD → refs/heads/master → c2

After 3rd commit:
  Commit: c3 (tree: t3, parents: [c2])
  HEAD → refs/heads/master → c3

Visualization:

  c1 ←─── c2 ←─── c3 ←─── HEAD
                            │
                            └── refs/heads/master

Tree DAG:

  t1 (root)
  ├─ blob: README (sha: a1)
  └─ blob: main.py (sha: b2)

  t2 (root)           ← Deduplication!
  ├─ blob: README (sha: a1)   [unchanged]
  ├─ blob: main.py (sha: c3)  [changed]
  └─ blob: utils.py (sha: d4) [new file]

  t3 (root)
  ├─ blob: README (sha: a1)   [unchanged]
  ├─ blob: main.py (sha: c3)  [unchanged]
  └─ blob: utils.py (sha: d4) [unchanged]
```

## DIRC Index Format

```
File: .git/index

Header (12 bytes):
┌────────────┬────────────┬────────────────┐
│ "DIRC"     │ Version: 2 │ Entries: 3     │
│ (4 bytes)  │ (4 bytes)  │ (4 bytes)      │
└────────────┴────────────┴────────────────┘

Entry 1 (62 + 8 + 8 = 78 bytes, padded to 80):
┌──────────────┬──────────────┬─────────────┬──────────────┬─────────┬──────────┐
│ Timestamps   │ Inode/Dev    │ Mode/Perms  │ UID/GID/Size │ SHA-1   │ Flags    │
│ (16 bytes)   │ (16 bytes)   │ (8 bytes)   │ (12 bytes)   │ (20 B)  │ (2 B)    │
└──────────────┴──────────────┴─────────────┴──────────────┴─────────┴──────────┘
                                                                        ↓
                                                                  path length
│ Path                      │ Padding │
│ "file.txt" (8 bytes) + \0 │ 4 bytes │
└──────────────────────────┴─────────┘

[Entry 2...]
[Entry 3...]

Checksum (20 bytes):
┌──────────────────────────────┐
│ SHA-1(all data before this)  │
└──────────────────────────────┘
```

## Tree Entry Sorting with Slash Quirk

```
Entries to sort:
  foo.c    (100644, file)
  foo      (040000, directory)
  foo-bar  (040000, directory)
  bar      (100644, file)

Without slash quirk (would be wrong):
  bar
  foo (file)
  foo-bar (directory)
  foo.c

With slash quirk (Git's way - CORRECT):
  Sort as if names are:
    foo.c           (no change)
    foo/ (+ slash)  (for directory)
    foo-bar/ (+ slash) (for directory)
    bar             (no change)

  ASCII sort of:
    bar           (0x62...)
    foo.c         (0x66, 0x6F, 0x6F, 0x2E)
    foo/          (0x66, 0x6F, 0x6F, 0x2F)  ← "/" is 0x2F
    foo-bar/      (0x66, 0x6F, 0x6F, 0x2D)  ← "-" is 0x2D

  Since 0x2D < 0x2E < 0x2F:
    bar
    foo-bar/
    foo.c
    foo/

Result (what Git actually stores):
  bar      (file)
  foo-bar  (directory)
  foo.c    (file)
  foo      (directory)
```

## Object Storage on Disk

```
Repository structure:

my_repo/
├── .git/
│   ├── objects/
│   │   ├── info/
│   │   ├── pack/
│   │   ├── a1/          ← 2-char prefix from hash
│   │   │   ├── b2c3d4...  ← Remaining 38 chars
│   │   │   ├── f5e6d7...
│   │   │   └── ...
│   │   ├── d4/
│   │   │   ├── e5f6a7...
│   │   │   └── ...
│   │   └── ...
│   ├── refs/
│   │   ├── heads/
│   │   │   ├── master    ← Contains: a1b2c3d4e5f6... (commit SHA)
│   │   │   ├── develop   ← Contains: x9y8z7w6v5u4... (commit SHA)
│   │   │   └── ...
│   │   ├── tags/
│   │   │   ├── v1.0      ← Contains: commit or tag SHA
│   │   │   └── ...
│   │   └── remotes/
│   ├── HEAD             ← Contains: "ref: refs/heads/master"
│   ├── index            ← DIRC binary format (staging area)
│   ├── config           ← INI format configuration
│   └── description      ← GitWeb description
│
├── file.txt             ← Working tree
├── main.py
└── README.md
```

## Object Type Identification via Header

```
File content: "hello"

Blob object:
  Header: b'blob 5\0'           ← Type identifies it as blob
  Content: b'hello'
  SHA-1(header + content) = a1b2c3...

Tree object (same content hypothetically):
  Header: b'tree 5\0'           ← Different header!
  Content: b'hello'
  SHA-1(header + content) = d4e5f6...  ← Different hash!

Commit object (same content hypothetically):
  Header: b'commit 5\0'         ← Different header!
  Content: b'hello'
  SHA-1(header + content) = x9y8z7...  ← Different hash!

This ensures:
  - Different types have different hashes
  - Same content in different types = different object IDs
  - Prevents confusion between object types
```

## Reference Resolution Flow

```
User asks: "What is HEAD?"

HEAD File Contents:     ref: refs/heads/master

Step 1: Read HEAD
  └─> "ref: refs/heads/master"
       ↓ (symbolic reference)

Step 2: Resolve refs/heads/master
  └─> File: .git/refs/heads/master
      Contents: "a1b2c3d4e5f6..." (commit SHA)
       ↓

Step 3: Result
  └─> a1b2c3d4e5f6 (commit object)


Alternative: Detached HEAD

HEAD File Contents:     a1b2c3d4e5f6 (direct SHA)

Step 1: Read HEAD
  └─> "a1b2c3d4e5f6"
       ↓ (direct reference, no resolution needed)

Step 2: Result
  └─> a1b2c3d4e5f6 (commit object)
```

## Phase Dependencies

```
Phase 5: CLI Interface (cli.py)
    ↓ depends on
Phase 4: Tree & Commit (tree_commit.py)
    ↓ depends on
┌───────────────────────────────────────┐
│                                       │
Phase 3: Index (index.py)    Phase 2: Objects (objects.py)
│         ↓ depends on       │         ↓ depends on
└───────────────────────────────────────┘
            ↓ both depend on
Phase 1: Repository (repository.py)
    ↓ depends on
    Python Standard Library (os, pathlib, configparser, struct, hashlib, zlib)
```

## Test Coverage Map

```
pygit/repository.py
├─ TestRepository::test_init_creates_structure
├─ TestRepository::test_config_read_write
├─ TestRepository::test_find_repository
└─ TestRepository::test_find_no_repository

pygit/objects.py
├─ TestObjects::test_blob_creation_and_hash
├─ TestObjects::test_blob_write_and_read
├─ TestObjects::test_tree_structure
├─ TestObjects::test_tree_sorting_with_slash_quirk
├─ TestObjects::test_commit_creation
└─ TestObjects::test_commit_write_and_read

pygit/index.py
├─ TestIndex::test_index_creation
├─ TestIndex::test_index_serialization
└─ TestIndex::test_index_read_write

Integration
└─ TestIntegration::test_add_and_commit_workflow

Total: 14 tests, 100% passing ✅
```

---

This visualization helps understand how PyGit components work together to implement Git's architecture.
