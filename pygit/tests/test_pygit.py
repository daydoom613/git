"""
Comprehensive tests for PyGit
"""

import unittest
import tempfile
import os
import sys
from pathlib import Path
import shutil

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from pygit.repository import Repository
from pygit.objects import Blob, Tree, Commit, object_write, object_read
from pygit.index import Index, IndexEntry
from pygit.tree_commit import write_tree, commit_tree


class TestRepository(unittest.TestCase):
    """Test Repository class."""

    def setUp(self):
        """Create a temporary directory for each test."""
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.test_dir)

    def test_init_creates_structure(self):
        """Test that init creates the required directory structure."""
        repo = Repository.create(self.test_dir)

        # Check that .git directory exists
        self.assertTrue((repo.gitdir).exists())

        # Check subdirectories
        self.assertTrue((repo.gitdir / 'objects').exists())
        self.assertTrue((repo.gitdir / 'objects' / 'info').exists())
        self.assertTrue((repo.gitdir / 'objects' / 'pack').exists())
        self.assertTrue((repo.gitdir / 'refs').exists())
        self.assertTrue((repo.gitdir / 'refs' / 'heads').exists())
        self.assertTrue((repo.gitdir / 'refs' / 'tags').exists())

        # Check HEAD file
        head_file = repo.repo_file('HEAD')
        self.assertTrue(head_file.exists())
        content = head_file.read_text()
        self.assertIn('ref:', content)

    def test_config_read_write(self):
        """Test reading and writing configuration."""
        repo = Repository.create(self.test_dir)

        # Read config
        config = repo.read_config()
        self.assertEqual(config.get('core', 'repositoryformatversion'), '0')
        self.assertEqual(config.get('core', 'bare'), 'false')

    def test_find_repository(self):
        """Test finding a repository by walking up directories."""
        repo = Repository.create(self.test_dir)

        # Create a subdirectory
        subdir = Path(self.test_dir) / 'subdir'
        subdir.mkdir()

        # Find repo from subdirectory
        found_repo = Repository.find(subdir)
        self.assertEqual(found_repo.gitdir, repo.gitdir)

    def test_find_no_repository(self):
        """Test that find raises error when no repository exists."""
        with self.assertRaises(Exception):
            Repository.find(self.test_dir)


class TestObjects(unittest.TestCase):
    """Test Git objects (Blob, Tree, Commit)."""

    def setUp(self):
        """Create a temporary repository for each test."""
        self.test_dir = tempfile.mkdtemp()
        self.repo = Repository.create(self.test_dir)

    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.test_dir)

    def test_blob_creation_and_hash(self):
        """Test creating a blob and computing its hash."""
        content = b'Hello, World!'
        blob = Blob(content)

        # The hash should be deterministic
        hash1 = blob._compute_hash()
        hash2 = blob._compute_hash()
        self.assertEqual(hash1, hash2)

        # The hash should be 40 characters (SHA-1 hex)
        self.assertEqual(len(hash1), 40)

    def test_blob_write_and_read(self):
        """Test writing a blob and reading it back."""
        content = b'Hello, World!'
        blob = Blob(content)

        # Write blob
        sha = object_write(self.repo, blob)

        # Read blob
        read_blob = object_read(self.repo, sha)

        # Should match
        self.assertEqual(read_blob.serialize(), content)

    def test_tree_structure(self):
        """Test creating and serializing a tree."""
        tree = Tree()
        blob_sha = 'a' * 40

        tree.add_item(0o100644, 'file.txt', blob_sha)
        tree.add_item(0o100755, 'script.sh', 'b' * 40)

        # Items should be sorted
        self.assertEqual(tree.items[0][1], 'file.txt')
        self.assertEqual(tree.items[1][1], 'script.sh')

    def test_tree_sorting_with_slash_quirk(self):
        """Test Git's tree sorting with the trailing slash quirk."""
        tree = Tree()

        # Add entries that test the sorting quirk
        tree.add_item(0o100644, 'foo.c', 'a' * 40)
        tree.add_item(0o040000, 'foo', 'b' * 40)  # Directory

        # With slash quirk: foo/ > foo.c (since . < /)
        # So foo.c should come before foo
        self.assertEqual(tree.items[0][1], 'foo.c')
        self.assertEqual(tree.items[1][1], 'foo')

    def test_commit_creation(self):
        """Test creating a commit object."""
        commit = Commit()
        commit.tree = 'a' * 40
        commit.parents = []
        commit.author = ('Test Author', 'test@example.com', 1234567890, 0)
        commit.committer = ('Test Committer', 'test@example.com', 1234567890, 0)
        commit.message = 'Initial commit'

        # Serialize and check format
        serialized = commit.serialize()
        self.assertIn(b'tree ', serialized)
        self.assertIn(b'author', serialized)
        self.assertIn(b'committer', serialized)
        self.assertIn(b'Initial commit', serialized)

    def test_commit_write_and_read(self):
        """Test writing and reading a commit."""
        commit = Commit()
        commit.tree = 'a' * 40
        commit.parents = []
        commit.author = ('Test Author', 'test@example.com', 1234567890, 0)
        commit.committer = ('Test Committer', 'test@example.com', 1234567890, 0)
        commit.message = 'Test message'

        # Write
        sha = object_write(self.repo, commit)

        # Read
        read_commit = object_read(self.repo, sha)

        # Verify
        self.assertEqual(read_commit.tree, 'a' * 40)
        self.assertEqual(read_commit.message, 'Test message')
        self.assertEqual(read_commit.author[0], 'Test Author')


class TestIndex(unittest.TestCase):
    """Test the Index (staging area)."""

    def setUp(self):
        """Create a temporary repository with some files."""
        self.test_dir = tempfile.mkdtemp()
        self.repo = Repository.create(self.test_dir)

        # Create test files
        test_file = Path(self.test_dir) / 'test.txt'
        test_file.write_text('Hello, World!')

    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.test_dir)

    def test_index_creation(self):
        """Test creating an index entry."""
        entry = IndexEntry(
            ctime=(1234567890, 0),
            mtime=(1234567890, 0),
            dev=1,
            ino=2,
            mode=0o100644,
            uid=1000,
            gid=1000,
            size=13,
            sha='a' * 40,
            path='test.txt'
        )

        self.assertEqual(entry.path, 'test.txt')
        self.assertEqual(entry.size, 13)

    def test_index_serialization(self):
        """Test serializing an index entry."""
        entry = IndexEntry(
            ctime=(1234567890, 0),
            mtime=(1234567890, 0),
            dev=1,
            ino=2,
            mode=0o100644,
            uid=1000,
            gid=1000,
            size=13,
            sha='a' * 40,
            path='test.txt'
        )

        data = entry.to_bytes()

        # Should be padded to 8-byte boundary
        self.assertEqual(len(data) % 8, 0)

    def test_index_read_write(self):
        """Test writing and reading an index file."""
        index = Index(self.repo)

        # Add an entry
        test_file = Path(self.test_dir) / 'test.txt'
        index.add('test.txt', 'a' * 40)

        # Write
        index.write()

        # Create new index and read
        index2 = Index(self.repo)
        self.assertIn('test.txt', index2.entries)
        self.assertEqual(index2.entries['test.txt'].sha, 'a' * 40)


class TestIntegration(unittest.TestCase):
    """Integration tests for the full workflow."""

    def setUp(self):
        """Create a temporary repository for each test."""
        self.test_dir = tempfile.mkdtemp()
        self.repo = Repository.create(self.test_dir)

        # Create a test file
        self.test_file = Path(self.test_dir) / 'hello.txt'
        self.test_file.write_text('Hello, Git!')

    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.test_dir)

    def test_add_and_commit_workflow(self):
        """Test the add and commit workflow."""
        # Create and write a blob
        content = self.test_file.read_bytes()
        blob = Blob(content)
        blob_sha = object_write(self.repo, blob)

        # Add to index
        index = Index(self.repo)
        index.add('hello.txt', blob_sha)
        index.write()

        # Create tree from index
        tree_sha = write_tree(self.repo, index)

        # Read tree and verify
        tree = object_read(self.repo, tree_sha)
        self.assertEqual(len(tree.items), 1)
        self.assertEqual(tree.items[0][1], 'hello.txt')
        self.assertEqual(tree.items[0][2], blob_sha)

        # Create commit
        commit_sha = commit_tree(
            self.repo,
            tree_sha,
            'Initial commit',
            author_name='Test User',
            author_email='test@example.com'
        )

        # Read commit and verify
        commit = object_read(self.repo, commit_sha)
        self.assertEqual(commit.tree, tree_sha)
        self.assertEqual(commit.message, 'Initial commit')


if __name__ == '__main__':
    unittest.main()
