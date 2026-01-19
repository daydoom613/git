"""
Index (DIRC) implementation: Handles the Git staging area.
Phase 3: Index Implementation
"""

import struct
import hashlib
import os
from pathlib import Path
from typing import Optional, List, Tuple, Dict
from dataclasses import dataclass


@dataclass
class IndexEntry:
    """Represents a single entry in the Git index."""

    ctime: Tuple[int, int]  # (seconds, nanoseconds)
    mtime: Tuple[int, int]  # (seconds, nanoseconds)
    dev: int
    ino: int
    mode: int
    uid: int
    gid: int
    size: int
    sha: str  # 40-char hex hash
    path: str  # relative path

    def to_bytes(self) -> bytes:
        """
        Serialize entry to bytes following DIRC format.
        
        Returns:
            Binary representation with padding
        """
        # Pack the fixed part (62 bytes)
        path_bytes = self.path.encode()
        flags = len(path_bytes) & 0xFFF  # Lower 12 bits contain path length

        fixed_part = struct.pack(
            '!10L20sH',
            self.ctime[0],
            self.ctime[1],
            self.mtime[0],
            self.mtime[1],
            self.dev,
            self.ino,
            self.mode,
            self.uid,
            self.gid,
            self.size,
            bytes.fromhex(self.sha),
            flags
        )

        # Add path
        entry = fixed_part + path_bytes

        # Add padding to 8-byte boundary
        padding_len = 8 - (len(entry) % 8)
        if padding_len < 8:
            entry += b'\x00' * padding_len

        return entry

    @staticmethod
    def from_bytes(data: bytes, offset: int) -> Tuple['IndexEntry', int]:
        """
        Parse an entry from bytes at the given offset.
        
        Args:
            data: Raw index file bytes
            offset: Current position in data
            
        Returns:
            Tuple of (IndexEntry, new_offset)
        """
        # Parse fixed part (62 bytes)
        fixed_size = 62
        fixed_data = data[offset:offset + fixed_size]

        ctime_sec, ctime_nsec, mtime_sec, mtime_nsec, dev, ino, mode, uid, gid, size, sha_bin, flags = struct.unpack(
            '!10L20sH',
            fixed_data
        )

        path_len = flags & 0xFFF
        offset += fixed_size

        # Read path
        path = data[offset:offset + path_len].decode()
        offset += path_len

        # Skip padding
        padding_len = 8 - ((fixed_size + path_len) % 8)
        if padding_len < 8:
            offset += padding_len

        entry = IndexEntry(
            ctime=(ctime_sec, ctime_nsec),
            mtime=(mtime_sec, mtime_nsec),
            dev=dev,
            ino=ino,
            mode=mode,
            uid=uid,
            gid=gid,
            size=size,
            sha=sha_bin.hex(),
            path=path
        )

        return entry, offset


class Index:
    """Represents the Git index (.git/index)."""

    def __init__(self, repo):
        """
        Initialize index from repository.
        
        Args:
            repo: Repository object
        """
        self.repo = repo
        self.entries: Dict[str, IndexEntry] = {}
        self.version = 2

        self._read()

    def _read(self) -> None:
        """Read the index file from disk."""
        index_path = self.repo.repo_file('index')

        if not index_path.exists():
            self.entries = {}
            return

        with open(index_path, 'rb') as f:
            data = f.read()

        # Read header
        if len(data) < 12:
            raise Exception("Invalid index file: too short")

        signature, version, entry_count = struct.unpack('!4sLL', data[:12])

        if signature != b'DIRC':
            raise Exception("Invalid index file: bad signature")

        self.version = version
        self.entries = {}

        # Read entries
        offset = 12
        for i in range(entry_count):
            entry, offset = IndexEntry.from_bytes(data, offset)
            self.entries[entry.path] = entry

        # Verify checksum (last 20 bytes)
        if len(data) >= offset + 20:
            expected_sha = data[-20:]
            computed_sha = hashlib.sha1(data[:-20]).digest()
            if expected_sha != computed_sha:
                raise Exception("Invalid index file: bad checksum")

    def write(self) -> None:
        """Write the index file to disk."""
        index_path = self.repo.repo_file('index')

        # Build header
        entries_list = sorted(self.entries.values(), key=lambda e: e.path)
        header = struct.pack(
            '!4sLL',
            b'DIRC',
            self.version,
            len(entries_list)
        )

        # Build entries
        entries_data = b''
        for entry in entries_list:
            entries_data += entry.to_bytes()

        # Combine and add checksum
        file_data = header + entries_data
        checksum = hashlib.sha1(file_data).digest()

        # Write to disk
        index_path.parent.mkdir(parents=True, exist_ok=True)
        with open(index_path, 'wb') as f:
            f.write(file_data)
            f.write(checksum)

    def add(self, path: str, sha: str) -> None:
        """
        Add or update an entry in the index.
        
        Args:
            path: Relative path to the file
            sha: SHA-1 hash of the blob
        """
        # Get file stats
        full_path = self.repo.worktree / path
        stat = os.lstat(full_path)

        # Create entry
        entry = IndexEntry(
            ctime=(int(stat.st_ctime), 0),
            mtime=(int(stat.st_mtime), 0),
            dev=stat.st_dev & 0xFFFFFFFF,  # Clamp to 32-bit
            ino=stat.st_ino & 0xFFFFFFFF,  # Clamp to 32-bit
            mode=self._mode_from_stat(stat),
            uid=stat.st_uid & 0xFFFFFFFF,  # Clamp to 32-bit
            gid=stat.st_gid & 0xFFFFFFFF,  # Clamp to 32-bit
            size=stat.st_size,
            sha=sha,
            path=path.replace('\\', '/')  # Normalize to forward slashes
        )

        self.entries[entry.path] = entry

    @staticmethod
    def _mode_from_stat(stat) -> int:
        """
        Convert os.stat result to Git mode.
        
        Args:
            stat: Result from os.lstat or os.stat
            
        Returns:
            Git mode (100644, 100755, etc.)
        """
        mode = stat.st_mode

        if mode & 0o100:  # Executable
            return 0o100755
        else:
            return 0o100644

    def remove(self, path: str) -> None:
        """
        Remove an entry from the index.
        
        Args:
            path: Relative path to the file
        """
        normalized = path.replace('\\', '/')
        if normalized in self.entries:
            del self.entries[normalized]

    def get_entry(self, path: str) -> Optional[IndexEntry]:
        """
        Get an entry from the index.
        
        Args:
            path: Relative path to the file
            
        Returns:
            IndexEntry if found, None otherwise
        """
        normalized = path.replace('\\', '/')
        return self.entries.get(normalized)

    def clear(self) -> None:
        """Clear all entries from the index."""
        self.entries.clear()
