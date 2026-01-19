# PyGit Technical Deep Dive

## Implementation Architecture

This document provides detailed technical explanations of key implementation decisions and architectural patterns used in PyGit.

## Part 1: The Object Database

### 1.1 Content-Addressable Storage

Git's fundamental innovation is treating the filesystem as a content-addressable database. Unlike traditional file systems that map filenames to content, Git maps content hashes to content.

```
Traditional FS:           Git Object Store:
filename → content        SHA-1(content) → content

file.txt → "hello"        a1b2c3 → compressed("hello")
README.md → "docs"        d4e5f6 → compressed("docs")
```

**Implementation Detail**: In [objects.py](objects.py#L340-L360), the `object_read()` function:
1. Takes a SHA-1 hash
2. Constructs the two-level path: `.git/objects/{sha[:2]}/{sha[2:]}`
3. Decompresses with `zlib.decompress()`
4. Parses the header to determine object type

This two-level sharding prevents the performance cliff of thousands of files in a single directory.

### 1.2 Object Header Format - The Hash Must Include Type

**Critical Decision**: Every object's hash includes a type-specific header:

```python
# Correct (matches canonical Git)
header = b'blob 5\0'
sha1(header + b'hello')

# Wrong (would produce a different hash)
sha1(b'hello')
```

**Why this matters**: Two blobs with identical content must have identical hashes. But a tree with the same content should have a different hash. The header ensures this:

```python
blob_hash  = SHA-1(b'blob 5\0hello')   # a1b2c3...
tree_hash  = SHA-1(b'tree 5\0hello')   # x9y8z7... (different!)
```

**Code location**: [objects.py#L56-L67]

### 1.3 Zlib Compression Strategy

Git compresses all objects using Python's `zlib` module at the default compression level. This is standard deflate compression (RFC 1951).

```python
# Writing
compressed = zlib.compress(header + content)  # Compress entire object

# Reading  
data = zlib.decompress(compressed)             # Decompress to get header + content
```

**Performance note**: Individual loose objects are stored separately. Production Git uses packfiles for better compression (beyond scope of this implementation).

## Part 2: The Tree Object - Merkle Tree Structure

### 2.1 Tree Serialization Format

A Tree object is a packed binary format that maps names to SHA-1s:

```
Entry 1: 100644 file.txt\0[20 bytes SHA]
Entry 2: 040000 subdir\0[20 bytes SHA]
Entry 3: 100755 script.sh\0[20 bytes SHA]
```

**Key Points**:
- Mode is stored in octal ASCII (e.g., "100644")
- Filename is null-terminated
- SHA-1 is stored as raw 20 bytes (not hex)
- No length field; entries are variable-size

**Code location**: [objects.py#L131-L180]

### 2.2 The Trailing Slash Quirk - Git's Hidden Sorting Rule

This is the most subtle and error-prone detail:

**Rule**: When sorting tree entries, directories are sorted as if their name ends with a slash `/`, even though the slash isn't stored.

**Why**: In Unix, `.` (0x2E) < `/` (0x2F), so `foo.c` sorts before `foo/`. But without the quirk:
- `foo` (file) would sort before `foo-bar` (directory)
- Breaking alphabetical expectations

**Example**:
```
Standard ASCII sort:
  foo < foo-bar (because '-' > null byte)

Git tree sort:  
  foo (file)    → "foo"
  foo-bar (dir) → "foo-bar/"
  Result: foo < foo-bar/ (because '-' < '/')
```

**Implementation**:
```python
def sort_key(item):
    mode, name, sha = item
    if mode == 0o040000:  # Directory
        return (name + '/').encode()
    return name.encode()

items.sort(key=sort_key)
```

**Code location**: [objects.py#L153-L163]

Failure to implement this rule results in incompatible tree hashes!

## Part 3: The Commit Object

### 3.1 Commit Format and Parsing

Commits are text-based metadata with a special structure:

```
tree {tree_sha}
parent {parent_sha}
[additional parent lines for merges]
author {name} <{email}> {timestamp} {tz}
committer {name} <{email}> {timestamp} {tz}

{commit message}
{can span multiple lines}
{blank line separates metadata from message}
```

**Implementation details**:
- Each line is key-value format (space-separated)
- Blank line marks metadata/message boundary  
- Multiple `parent` lines for merge commits
- Author and committer can differ

**Timestamp format**: Unix epoch seconds + timezone offset in `±HHMM` format

**Code location**: [objects.py#L216-L265]

### 3.2 DAG Structure

Commits form a Directed Acyclic Graph (DAG):
- Each commit has zero or more parents
- The initial commit has no parents
- Merge commits have multiple parents

```
Initial Commit (no parents)
       ↓
Second Commit (1 parent)
       ↓
Third Commit (1 parent) ─────┐
       ↓                      │
Fourth Commit (1 parent)      │
                              │
Feature Branch ──────────────┘
       ↓
Merge Commit (2 parents)
```

This DAG structure provides complete project history with branch information.

## Part 4: The Index (DIRC Format)

### 4.1 Binary Format Specification

The `.git/index` file is a carefully packed binary format designed for performance:

```
Header (12 bytes):
  Signature: "DIRC" (4 bytes)
  Version: 2-4 (4 bytes, big-endian)
  Entries: N (4 bytes, big-endian)

Per-Entry (variable, 8-byte aligned):
  ctime seconds (4 bytes)
  ctime nanoseconds (4 bytes)
  mtime seconds (4 bytes)
  mtime nanoseconds (4 bytes)
  dev (4 bytes)
  ino (4 bytes)
  mode (4 bytes): 100644, 100755, 040000, 120000, 160000
  uid (4 bytes)
  gid (4 bytes)
  size (4 bytes)
  sha1 (20 bytes, binary)
  flags (2 bytes): lower 12 bits = path length
  path (variable)
  padding: 0-7 bytes to 8-byte boundary

Checksum (20 bytes):
  SHA-1 of all data before this
```

**Code location**: [index.py#L26-L95]

### 4.2 Entry Padding to 8-Byte Boundaries

This is crucial for performance on 64-bit systems:

```python
# Example: "file.txt" (8 bytes) + flags (2 bytes) + sha (20 bytes) = 30 bytes
# Fixed fields: 40 bytes (8 × 4-byte timestamps + 6 × 4-byte values)
# Total: 40 + 8 + 2 + 20 = 70 bytes

# Need padding to next 8-byte boundary
# 70 % 8 = 6, so need 2 bytes of padding (8 - 6)
# Final entry size: 72 bytes (divisible by 8)
```

**Why 8 bytes**: Aligns to 64-bit word boundaries for efficient memory access.

**Formula**:
```python
entry_size = 62 + len(path)  # 62 = fixed fields
padding = 8 - (entry_size % 8)
if padding == 8:
    padding = 0
```

**Code location**: [index.py#L52-L56]

### 4.3 Filesystem Metadata Caching

The index stores filesystem metadata to detect changes quickly:

```python
Index Entry:
  mtime: When file was last modified
  ctime: When file metadata changed
  ino: Inode number (identifies file in filesystem)
  dev: Device number (which disk?)
  mode: Permissions + file type
  uid/gid: Owner
  size: File size in bytes
```

**Optimization**: Git can skip hashing a file if:
- mtime hasn't changed
- ctime hasn't changed
- inode hasn't changed
- file size matches

**Platform Considerations**: Windows doesn't have true inodes. PyGit clamps stat values to 32-bit:

```python
dev=stat.st_dev & 0xFFFFFFFF,  # Clamp to 32-bit
ino=stat.st_ino & 0xFFFFFFFF,  # Clamp to 32-bit
```

**Code location**: [index.py#L208-L220]

## Part 5: References and HEAD

### 5.1 Reference Files

References (branches and tags) are simply text files containing SHA-1s:

```
.git/refs/heads/main    → "a1b2c3d4e5f6..."
.git/refs/heads/develop → "x9y8z7w6v5u4..."
.git/refs/tags/v1.0     → "m1l2k3j4i5h6..."
```

Each file is a single line with the hex SHA-1 of the commit it points to.

### 5.2 HEAD - The Special Reference

HEAD is unique - it can be either:
1. **Symbolic reference**: Points to another reference
   ```
   ref: refs/heads/master
   ```
2. **Direct reference**: Points directly to a commit (detached HEAD)
   ```
   a1b2c3d4e5f6...
   ```

**Code location**: [tree_commit.py#L99-L120]

**Workflow**:
- Normal case: HEAD → refs/heads/main → commit SHA
- Detached HEAD: HEAD → commit SHA directly

## Part 6: The Workflow - git add and git commit

### 6.1 git add Workflow

`git add` performs three steps:

```python
def cmd_add(args):
    repo = Repository.find()
    index = Index(repo)  # Step 1: Load current index
    
    for path in args.files:
        # Step 2: Create blob object
        with open(path, 'rb') as f:
            blob = Blob(f.read())
        blob_sha = object_write(repo, blob)
        
        # Step 3: Update index entry
        index.add(path, blob_sha)
    
    index.write()  # Write updated index to disk
```

**Key insight**: `git add` doesn't modify Git's object database when files already exist. It just updates the mutable index file.

**Code location**: [cli.py#L25-L50]

### 6.2 git commit Workflow

`git commit` creates the immutable object graph:

```python
def cmd_commit(args):
    repo = Repository.find()
    index = Index(repo)
    
    # Step 1: Create tree from index (snapshots directory structure)
    tree_sha = write_tree(repo, index)
    
    # Step 2: Get parent commit
    parent_sha = resolve_head(repo)
    
    # Step 3: Create commit object
    commit_sha = commit_tree(repo, tree_sha, args.message, parent=parent_sha)
    
    # Step 4: Update HEAD to point to new commit
    set_head(repo, commit_sha)
```

**Order matters**:
1. Tree must be created before commit (tree is content of commit)
2. Commit must be created before HEAD update
3. HEAD update makes commit reachable

**Code location**: [cli.py#L52-L68]

## Part 7: Error Prevention Strategies

### 7.1 SHA-1 as Primary Key

Using the hash as the primary key provides:

1. **Content integrity**: Any corruption changes the hash
2. **Deduplication**: Identical content = identical hash
3. **Immutability**: Objects can never be modified (new hash)

### 7.2 Checksum Verification

Index file includes a SHA-1 checksum of its contents:

```python
# Writing
file_data = header + entries
checksum = hashlib.sha1(file_data).digest()
with open(index_file, 'wb') as f:
    f.write(file_data)
    f.write(checksum)  # Last 20 bytes

# Reading
actual_data = f.read()[:-20]
stored_checksum = f.read()[-20:]
computed_checksum = hashlib.sha1(actual_data).digest()
assert computed_checksum == stored_checksum
```

**Code location**: [index.py#L159-P173]

### 7.3 Structured Binary Format

Using fixed struct formats prevents parsing bugs:

```python
# Unpacking (big-endian for network compatibility)
header = struct.unpack('!4sLL', data[:12])
# ! = network byte order (big-endian)
# 4s = 4-byte string (signature)
# LL = two unsigned longs (4 bytes each)
```

## Performance Characteristics

| Operation | Time | Notes |
|-----------|------|-------|
| Add file | O(1) | Just updates index |
| Commit | O(n) | Must hash all files, create trees |
| Hash object | O(file_size) | SHA-1 requires reading entire file |
| Find object | O(1) | Two-level directory lookup |
| Log | O(commit_count) | Must traverse DAG |

## Compatibility Notes

PyGit creates repositories that are **fully compatible** with canonical Git when:
- Hashing includes proper header format
- Tree entries are sorted with the trailing slash quirk
- Index uses correct DIRC format
- Timestamp formats match

You can use both PyGit and Git on the same repository!

## Future Optimization Opportunities

1. **Packfiles**: Replace loose objects with `.pack` + `.idx` files for 50-100x compression
2. **Delta encoding**: Store diff between objects rather than full content
3. **Parallel hashing**: Hash multiple files concurrently
4. **Memory-mapped index**: Use mmap for large repositories
5. **Bloom filters**: Speed up ref lookups in large repositories

## References

- [Git Book - Git Internals](https://git-scm.com/book/en/v2/Git-Internals-Plumbing-and-Porcelain)
- [Git Documentation](https://git-scm.com/docs)
- [Index Format Specification](https://git-scm.com/docs/index-format)
