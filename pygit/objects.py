"""
Object system: Implements Git objects (Blob, Tree, Commit).
Phase 2: Object Plumbing
"""

import hashlib
import zlib
import struct
import binascii
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Union
from abc import ABC, abstractmethod
from datetime import datetime
import time


class GitObject(ABC):
    """Abstract base class for all Git objects."""

    def __init__(self, data: Optional[bytes] = None):
        """
        Initialize a Git object.
        
        Args:
            data: The raw object data (without header)
        """
        self.data = data

    @property
    @abstractmethod
    def type(self) -> str:
        """Return the object type (e.g., 'blob', 'tree', 'commit')."""
        pass

    def serialize(self) -> bytes:
        """
        Serialize the object data.
        
        Returns:
            Raw bytes to be stored
        """
        return self.data if self.data else b''

    def deserialize(self, data: bytes) -> None:
        """
        Deserialize raw data into the object.
        
        Args:
            data: Raw bytes from the object store
        """
        self.data = data

    def _compute_hash(self) -> str:
        """
        Compute the SHA-1 hash of this object following Git's format.
        
        Returns:
            40-character hex hash
        """
        # Get the serialized data
        content = self.serialize()

        # Build header: {type} {size}\0
        header = f'{self.type} {len(content)}'.encode() + b'\0'

        # Compute SHA-1 of header + content
        full_data = header + content
        sha1 = hashlib.sha1(full_data)

        return sha1.hexdigest()


class Blob(GitObject):
    """Represents a Git blob (file content)."""

    @property
    def type(self) -> str:
        return 'blob'

    def serialize(self) -> bytes:
        return self.data


class Tree(GitObject):
    """Represents a Git tree (directory listing)."""

    def __init__(self, data: Optional[bytes] = None):
        super().__init__(data)
        self.items: List[Tuple[int, str, str]] = []  # List of (mode, name, sha)

    @property
    def type(self) -> str:
        return 'tree'

    def add_item(self, mode: int, name: str, sha: str) -> None:
        """
        Add an entry to the tree.
        
        Args:
            mode: File mode (100644, 100755, 040000, 120000, 160000)
            name: Filename/dirname
            sha: SHA-1 hash (hex string)
        """
        # Remove existing item with same name if present
        self.items = [(m, n, s) for m, n, s in self.items if n != name]

        # Add the new item
        self.items.append((mode, name, sha))

        # Re-sort using Git's sorting rules
        self._sort_items()

    def _sort_items(self) -> None:
        """Sort items using Git's tree sorting rules (with trailing slash quirk)."""
        def sort_key(item: Tuple[int, str, str]) -> bytes:
            mode, name, sha = item
            # Apply the trailing slash quirk for directories
            if mode == 0o040000:  # Directory
                return (name + '/').encode()
            else:
                return name.encode()

        self.items.sort(key=sort_key)

    def serialize(self) -> bytes:
        """
        Serialize the tree to binary format.
        
        Returns:
            Binary tree data
        """
        result = b''

        for mode, name, sha in self.items:
            # Mode as string + space
            mode_str = f'{mode:o}'.encode()
            result += mode_str + b' '

            # Name with null terminator
            result += name.encode() + b'\0'

            # SHA-1 as binary (20 bytes)
            result += bytes.fromhex(sha)

        return result

    def deserialize(self, data: bytes) -> None:
        """
        Deserialize binary tree data.
        
        Args:
            data: Raw tree bytes
        """
        self.items = []
        pos = 0

        while pos < len(data):
            # Read mode (until space)
            space_pos = data.find(b' ', pos)
            mode_str = data[pos:space_pos].decode()
            mode = int(mode_str, 8)
            pos = space_pos + 1

            # Read name (until null)
            null_pos = data.find(b'\0', pos)
            name = data[pos:null_pos].decode()
            pos = null_pos + 1

            # Read SHA-1 (20 bytes)
            sha_bin = data[pos:pos + 20]
            sha = sha_bin.hex()
            pos += 20

            self.items.append((mode, name, sha))


class Commit(GitObject):
    """Represents a Git commit."""

    def __init__(self, data: Optional[bytes] = None):
        super().__init__(data)
        self.tree: Optional[str] = None
        self.parents: List[str] = []
        self.author: Optional[Tuple[str, str, int, int]] = None  # name, email, timestamp, tz_offset
        self.committer: Optional[Tuple[str, str, int, int]] = None
        self.message: str = ''

    @property
    def type(self) -> str:
        return 'commit'

    def serialize(self) -> bytes:
        """
        Serialize the commit to Git format.
        
        Returns:
            Binary commit data
        """
        result = b''

        # Tree
        if self.tree:
            result += f'tree {self.tree}\n'.encode()

        # Parents
        for parent in self.parents:
            result += f'parent {parent}\n'.encode()

        # Author
        if self.author:
            result += self._format_person('author', self.author) + b'\n'

        # Committer
        if self.committer:
            result += self._format_person('committer', self.committer) + b'\n'

        # Message
        result += b'\n'  # Blank line separates metadata from message
        result += self.message.encode()

        return result

    def deserialize(self, data: bytes) -> None:
        """
        Deserialize commit data.
        
        Args:
            data: Raw commit bytes
        """
        self.data = data
        lines = data.split(b'\n')

        i = 0
        # Parse metadata lines
        while i < len(lines):
            line = lines[i]
            if not line:
                # Empty line marks end of metadata
                i += 1
                break

            parts = line.split(b' ', 1)
            if len(parts) != 2:
                i += 1
                continue

            key, value = parts

            if key == b'tree':
                self.tree = value.decode()
            elif key == b'parent':
                self.parents.append(value.decode())
            elif key == b'author':
                self.author = self._parse_person(value)
            elif key == b'committer':
                self.committer = self._parse_person(value)

            i += 1

        # Rest is the message
        self.message = b'\n'.join(lines[i:]).decode()

    @staticmethod
    def _format_person(key: str, person: Tuple[str, str, int, int]) -> bytes:
        """
        Format a person (author/committer) line.
        
        Args:
            key: 'author' or 'committer'
            person: (name, email, timestamp, tz_offset_seconds)
            
        Returns:
            Formatted person line as bytes
        """
        name, email, timestamp, tz_offset = person

        # Convert timezone offset seconds to +/-HHMM format
        tz_hours = abs(tz_offset) // 3600
        tz_mins = (abs(tz_offset) % 3600) // 60
        tz_sign = '+' if tz_offset >= 0 else '-'
        tz_str = f'{tz_sign}{tz_hours:02d}{tz_mins:02d}'

        return f'{key} {name} <{email}> {timestamp} {tz_str}'.encode()

    @staticmethod
    def _parse_person(data: bytes) -> Tuple[str, str, int, int]:
        """
        Parse a person (author/committer) line.
        
        Args:
            data: Person line data
            
        Returns:
            (name, email, timestamp, tz_offset_seconds)
        """
        s = data.decode()

        # Format: name <email> timestamp tz
        email_start = s.rfind('<')
        email_end = s.rfind('>')

        name = s[:email_start].strip()
        email = s[email_start + 1:email_end].strip()

        rest = s[email_end + 1:].strip().split()
        timestamp = int(rest[0])

        # Parse timezone offset
        tz_str = rest[1]
        tz_sign = 1 if tz_str[0] == '+' else -1
        tz_hours = int(tz_str[1:3])
        tz_mins = int(tz_str[3:5])
        tz_offset = tz_sign * (tz_hours * 3600 + tz_mins * 60)

        return (name, email, timestamp, tz_offset)


def object_read(repo, sha: str) -> GitObject:
    """
    Read an object from the repository.
    
    Args:
        repo: Repository object
        sha: SHA-1 hash of the object
        
    Returns:
        Deserialized GitObject (Blob, Tree, or Commit)
    """
    # Construct the path: .git/objects/XX/YYYYYY...
    obj_path = repo.repo_file('objects', sha[:2], sha[2:])

    if not obj_path.exists():
        raise Exception(f"Object {sha} not found")

    # Read and decompress
    with open(obj_path, 'rb') as f:
        compressed = f.read()

    data = zlib.decompress(compressed)

    # Parse header
    space_pos = data.find(b' ')
    null_pos = data.find(b'\0')

    obj_type = data[:space_pos].decode()
    obj_size = int(data[space_pos + 1:null_pos].decode())
    obj_data = data[null_pos + 1:]

    # Instantiate correct object type
    if obj_type == 'blob':
        obj = Blob(obj_data)
    elif obj_type == 'tree':
        obj = Tree()
        obj.deserialize(obj_data)
    elif obj_type == 'commit':
        obj = Commit()
        obj.deserialize(obj_data)
    else:
        raise Exception(f"Unknown object type: {obj_type}")

    return obj


def object_write(repo, obj: GitObject, actually_write: bool = True) -> str:
    """
    Write an object to the repository.
    
    Args:
        repo: Repository object
        obj: GitObject to write
        actually_write: If False, only compute the hash
        
    Returns:
        SHA-1 hash of the object
    """
    data = obj.serialize()

    # Build header
    header = f'{obj.type} {len(data)}'.encode() + b'\0'
    full = header + data

    # Compute hash
    sha1 = hashlib.sha1(full).hexdigest()

    if actually_write:
        # Compute path
        path = repo.repo_file('objects', sha1[:2], sha1[2:], mkdir=True)

        if not path.exists():
            # Compress and write
            compressed = zlib.compress(full)
            with open(path, 'wb') as f:
                f.write(compressed)

    return sha1


def object_find(repo, name: str, fmt: Optional[str] = None) -> str:
    """
    Find an object by name or hash.
    
    Args:
        repo: Repository object
        name: Object identifier (short hash, branch name, etc.)
        fmt: Optional object type filter
        
    Returns:
        Full SHA-1 hash of the object
    """
    # For now, only handle full and short hashes
    if name.startswith("HEAD"):
        name = ref_resolve(repo, name)

    # Try as direct hash
    candidates = []

    # Check .git/objects for matching hashes
    objects_dir = repo.repo_dir('objects')
    for prefix_dir in objects_dir.iterdir():
        if not prefix_dir.is_dir() or prefix_dir.name in ('info', 'pack'):
            continue

        for obj_file in prefix_dir.iterdir():
            full_hash = prefix_dir.name + obj_file.name
            if full_hash.startswith(name):
                candidates.append(full_hash)

    if len(candidates) == 0:
        raise Exception(f"Object {name} not found")
    elif len(candidates) > 1:
        raise Exception(f"Ambiguous object reference: {name}")

    return candidates[0]


def ref_resolve(repo, ref: str) -> str:
    """
    Resolve a reference to its SHA-1.
    
    Args:
        repo: Repository object
        ref: Reference name (e.g., 'refs/heads/master')
        
    Returns:
        SHA-1 hash
    """
    path = repo.repo_file(ref)

    # If it's a direct SHA, return it
    if len(ref) == 40 and all(c in '0123456789abcdef' for c in ref):
        return ref

    if path.exists():
        content = path.read_text().strip()
    else:
        # Check if it's a symbolic reference
        head_path = repo.repo_file('HEAD')
        if head_path.exists():
            head_content = head_path.read_text().strip()
            if head_content.startswith('ref: '):
                return ref_resolve(repo, head_content[5:])

        raise Exception(f"Reference {ref} not found")

    # If it starts with "ref: ", it's symbolic
    if content.startswith('ref: '):
        return ref_resolve(repo, content[5:])

    # Otherwise it's a direct hash
    return content
