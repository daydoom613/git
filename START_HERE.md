# PyGit: Where to Start

This document guides you through the PyGit implementation, helping you understand both how to use it and how it works internally.

## Reading Order

Depending on your goal, follow one of these reading paths:

### Path 1: "I want to USE PyGit" ⚙️

1. **[QUICKSTART.md](QUICKSTART.md)** - 5 min
   - Basic installation
   - Quick commands
   - Simple workflow examples

2. **[README.md](README.md)** - 15 min
   - Command reference
   - All supported commands
   - Troubleshooting

3. **Try it out** - 10 min
   ```bash
   python -m pygit init test_project
   cd test_project
   echo "test" > file.txt
   python -m pygit add file.txt
   python -m pygit commit -m "First commit"
   python -m pygit log
   ```

### Path 2: "I want to UNDERSTAND Git internals" 🧠

1. **[README.md](README.md)** - 15 min
   - Architecture overview
   - Object system basics

2. **[ARCHITECTURE_DIAGRAMS.md](ARCHITECTURE_DIAGRAMS.md)** - 10 min
   - Visual representation
   - Data flows
   - Format structures

3. **[PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)** - 10 min
   - Design principles
   - Implementation decisions
   - File formats

4. **[TECHNICAL.md](TECHNICAL.md)** - 30 min
   - Deep technical explanations
   - Binary format specifications
   - Edge cases (trailing slash quirk, etc.)

5. **Explore the code** - 30+ min
   - Start with `pygit/objects.py` (core concepts)
   - Then `pygit/index.py` (binary formats)
   - Finally `pygit/repository.py` (file structure)

### Path 3: "I want to STUDY the implementation" 👨‍💻

1. **Run the tests first** - 2 min
   ```bash
   python -m unittest pygit.tests.test_pygit -v
   # Output: Ran 14 tests in 0.119s - OK
   ```

2. **[PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)** - Architecture
   - Understand the 5-phase design
   - See which files implement what

3. **[INDEX.md](INDEX.md)** - Component breakdown
   - Detailed description of each module
   - File sizes and responsibility

4. **Study the code in order**:

   **Phase 1** (`pygit/repository.py` - 200 LOC)
   - How `.git` directory is created
   - Configuration management
   
   **Phase 2** (`pygit/objects.py` - 470 LOC)
   - Blob implementation
   - Tree implementation
   - Commit implementation
   - **Focus on**: Hash computation, serialization, tree sorting quirk
   
   **Phase 3** (`pygit/index.py` - 270 LOC)
   - DIRC format parsing
   - Entry serialization
   - **Focus on**: Struct packing, padding calculation, checksum verification
   
   **Phase 4** (`pygit/tree_commit.py` - 180 LOC)
   - write_tree() recursive logic
   - commit_tree() object creation
   
   **Phase 5** (`pygit/cli.py` - 300 LOC)
   - Command implementations
   - Argument parsing

5. **[TECHNICAL.md](TECHNICAL.md)** - Detailed explanations
   - How each component works
   - Why design decisions were made
   - Compatibility notes

### Path 4: "I want to extend/modify it" 🛠️

1. Understand the current architecture
   - Follow Path 3 up through studying the code

2. Run tests and understand what they test
   - `python -m unittest pygit.tests.test_pygit -v`
   - Read `pygit/tests/test_pygit.py`

3. Identify what you want to add/change
   - Run the demo: `python demo.py`
   - Experiment with current functionality

4. Modify the code
   - Start with small changes
   - Run tests after each change
   - See [TECHNICAL.md](TECHNICAL.md) for design principles

5. Add tests for your changes
   - Update `pygit/tests/test_pygit.py`
   - Ensure all tests still pass

## Key Concepts to Understand

### 1. Content-Addressable Storage ✓

**What**: Objects are identified by SHA-1 hash of their content
**Why**: Automatic deduplication + integrity verification
**Example**: 
```python
blob = Blob(b'hello')
sha = object_write(repo, blob)  # Returns: a1b2c3...
# Same content in 2 different files = same blob (not duplicated!)
```

### 2. Immutable Objects ✓

**What**: Once created, objects never change
**Why**: Preserves history, prevents accidental modifications
**Example**:
```python
# If we want to change a file:
# Old: Blob(sha: a1b2c3)
# New: Blob(sha: d4e5f6)  # Different hash = different object
# Old blob remains in database
```

### 3. DAG (Directed Acyclic Graph) ✓

**What**: Commits form a graph with parent pointers
**Why**: Enables efficient branching and merging
**Example**:
```
Commit 1 (initial)
    ↓
Commit 2 (parent: 1)
    ↓
Commit 3 (parent: 2)
```

### 4. Merkle Trees ✓

**What**: Directory structure encoded as tree of hashes
**Why**: Enables efficient change detection
**Example**:
```
Tree root
├─ file1: blob a1
├─ file2: blob b2
└─ subdir: tree x9 (another hash)
```

### 5. Binary Formats ✓

**What**: Careful byte packing for efficiency
**Why**: Performance on 64-bit systems
**Example**: Index entries align to 8-byte boundaries

## Frequently Asked Questions

### "Why does Tree sorting matter?"

Git sorts tree entries with directories as if they had a trailing `/`:
- Without: `foo` (directory) < `foo.c` (file)  ❌
- With: `foo.c` (file) < `foo/` (directory)   ✓

This prevents tree hashes from differing based on insertion order.

### "Why include the object type in the hash?"

If two different object types had the same content, they'd have the same hash, causing confusion:
```python
blob_sha  = SHA-1(b'blob 5\0hello')    # a1b2c3...
tree_sha  = SHA-1(b'tree 5\0hello')    # d4e5f6... (different!)
```

### "Why 8-byte alignment in the index?"

64-bit systems access memory most efficiently when data aligns to 8-byte boundaries. PyGit does this to match Git's performance optimization.

### "Can I use PyGit with actual Git?"

Yes! PyGit creates Git-compatible objects. You can:
- Initialize with PyGit, clone with Git
- Initialize with Git, add/commit with PyGit
- Mix commands from both tools on the same repository

### "Why no network operations?"

PyGit focuses on demonstrating architecture, not production features. Adding push/pull would require:
- SSH/HTTPS protocol
- Network connectivity
- Authentication handling
- Delta transmission

These add implementation complexity without teaching architectural lessons.

## Common Tasks

### Install
```bash
cd /path/to/pygit
pip install -e .
python -m pygit --help
```

### Test Everything
```bash
python -m unittest pygit.tests.test_pygit -v
```

### Quick Demo
```bash
python demo.py
```

### Debug an Issue
```bash
# Check your repo structure
ls -la .git
python -m pygit log                    # View commits
python -m pygit cat-file -p <sha>      # Inspect objects
python -m pygit ls-tree <tree-sha>     # View tree structure
```

### Understand a specific phase
```bash
# Phase 1: Repository
grep -n "class Repository" pygit/repository.py
# Phase 2: Objects
grep -n "class.*GitObject\|class Blob\|class Tree\|class Commit" pygit/objects.py
# Phase 3: Index
grep -n "class Index" pygit/index.py
# Phase 4: Tree & Commit
grep -n "def write_tree\|def commit_tree" pygit/tree_commit.py
# Phase 5: CLI
grep -n "def cmd_" pygit/cli.py
```

## Documentation Map

```
START HERE
    │
    ├─→ Want to USE it?
    │   └─→ QUICKSTART.md
    │       └─→ README.md
    │           └─→ Try it!
    │
    ├─→ Want to UNDERSTAND Git?
    │   └─→ README.md
    │       └─→ ARCHITECTURE_DIAGRAMS.md
    │           └─→ PROJECT_OVERVIEW.md
    │               └─→ TECHNICAL.md
    │                   └─→ Read code
    │
    ├─→ Want to STUDY implementation?
    │   └─→ PROJECT_OVERVIEW.md
    │       └─→ INDEX.md
    │           └─→ Explore pygit/ directory
    │               └─→ TECHNICAL.md
    │
    └─→ Want to EXTEND it?
        └─→ Run tests first
            └─→ Study code
                └─→ Add tests
                    └─→ Implement changes
```

## Key Files to Read

### For Understanding Architecture
1. **README.md** - Start here for overview
2. **ARCHITECTURE_DIAGRAMS.md** - Visual representation
3. **PROJECT_OVERVIEW.md** - Design philosophy

### For Learning Implementation
1. **pygit/objects.py** - Core concepts (Blob, Tree, Commit)
2. **pygit/index.py** - Binary format details
3. **pygit/repository.py** - Directory structure

### For Deep Technical Knowledge
1. **TECHNICAL.md** - Every detail explained
2. **pygit/tree_commit.py** - High-level operations
3. **pygit/cli.py** - Command mapping

## Test Reading Order

1. **Simple tests first**
   - `test_blob_creation_and_hash` - Understand hashing
   - `test_tree_structure` - Understand trees
   - `test_commit_creation` - Understand commits

2. **Complex tests next**
   - `test_tree_sorting_with_slash_quirk` - Understand Git's quirk
   - `test_index_serialization` - Understand binary formats
   - `test_add_and_commit_workflow` - Integration

## Performance Characteristics

| Task | Complexity | Optimizable? |
|------|-----------|-------------|
| Add file | O(file_size) | Need: parallel hashing |
| Commit | O(n files) | Need: packfiles, delta |
| Log | O(commits) | Need: graph caching |
| Read object | O(1) | Already optimal |

## Next Steps After Learning

1. **Understand packfiles** (mentioned in TECHNICAL.md)
   - How to implement `.pack` and `.idx` files
   - Delta compression for efficiency

2. **Implement a new command**
   - `git checkout` for switching commits
   - `git branch` for branch management

3. **Add network support**
   - Understand Git protocol
   - Implement push/pull

4. **Performance optimization**
   - Profile the code
   - Add caching layers
   - Parallel operations

## Troubleshooting Learning

### "I don't understand X"
- Check TECHNICAL.md first (likely explained there)
- Look at the test for that feature
- Read the source code with inline comments
- Look at PROJECT_OVERVIEW.md design section

### "I don't understand the binary format"
- See TECHNICAL.md Part 4 "The Index"
- Look at ARCHITECTURE_DIAGRAMS.md "DIRC Index Format"
- Read pygit/index.py with test case

### "How does the tree sorting work?"
- See TECHNICAL.md Part 2.2
- See ARCHITECTURE_DIAGRAMS.md "Tree Entry Sorting with Slash Quirk"
- Look at test: `test_tree_sorting_with_slash_quirk`

### "I want to modify Phase X"
- See INDEX.md for which file implements Phase X
- Read that phase's section in PROJECT_OVERVIEW.md
- Look at relevant tests
- See TECHNICAL.md for detailed explanations

## Learning Outcomes

After going through PyGit, you'll understand:

✓ Git is not magic - it's algorithms and data structures
✓ Content addressing enables deduplication
✓ DAGs efficiently represent project history
✓ Binary formats matter for performance
✓ Merkle trees enable efficient verification
✓ How to build systems with immutable data
✓ File I/O, compression, and packing techniques

## Recommended Time Investment

| Goal | Time | Path |
|------|------|------|
| Use it | 30 min | Path 1 |
| Understand Git | 2 hours | Path 2 |
| Study implementation | 4-6 hours | Path 3 |
| Extend/modify it | 8+ hours | Path 4 |

## Support Resources

- **Questions about Git**: [Git Book](https://git-scm.com/book/)
- **Questions about code**: Read docstrings and comments
- **Questions about design**: See TECHNICAL.md and PROJECT_OVERVIEW.md
- **Debugging issues**: Check tests for working examples

---

**Happy learning!** 🎓

Start with the path that matches your goal, and don't hesitate to jump between documents as you learn.
