#!/usr/bin/env python3
"""
PyGit Demo: Demonstrates the Git implementation in action.

This script shows:
1. Repository initialization
2. File staging (adding to index)
3. Creating commits
4. Viewing commit history
5. Inspecting Git objects
"""

import tempfile
import shutil
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from pygit.repository import Repository
from pygit.objects import Blob, object_write, object_read
from pygit.index import Index
from pygit.tree_commit import write_tree, commit_tree, resolve_head


def demo():
    """Run a comprehensive demo of PyGit."""
    
    # Create a temporary directory for the demo
    demo_dir = tempfile.mkdtemp(prefix='pygit_demo_')
    print(f"Demo repository: {demo_dir}\n")
    
    try:
        # Step 1: Initialize a repository
        print("=" * 60)
        print("Step 1: Initialize Repository")
        print("=" * 60)
        repo = Repository.create(demo_dir)
        print(f"✓ Created repository at {repo.gitdir}\n")
        
        # Step 2: Create some files
        print("=" * 60)
        print("Step 2: Create Files")
        print("=" * 60)
        
        files = {
            'README.md': b'# My Project\n\nThis is a sample project.\n',
            'hello.py': b'print("Hello from PyGit!")\n',
            'config.txt': b'# Configuration file\nversion=1.0\n',
        }
        
        for filename, content in files.items():
            filepath = Path(demo_dir) / filename
            filepath.write_bytes(content)
            print(f"✓ Created {filename}")
        print()
        
        # Step 3: Stage files (add to index)
        print("=" * 60)
        print("Step 3: Stage Files (git add)")
        print("=" * 60)
        
        index = Index(repo)
        
        for filename, content in files.items():
            # Create blob
            blob = Blob(content)
            blob_sha = object_write(repo, blob)
            print(f"  {filename:20} → blob {blob_sha[:8]}...")
            
            # Add to index
            index.add(filename, blob_sha)
        
        # Write index
        index.write()
        print(f"\n✓ Staged {len(files)} files to index\n")
        
        # Step 4: Show index contents
        print("=" * 60)
        print("Step 4: Show Staged Files")
        print("=" * 60)
        print(f"{'File':<20} {'Mode':>6} {'SHA-1':<40}")
        print("-" * 68)
        
        for path, entry in sorted(index.entries.items()):
            mode_str = f'{entry.mode:o}'
            print(f"{path:<20} {mode_str:>6} {entry.sha}")
        print()
        
        # Step 5: Create tree from index
        print("=" * 60)
        print("Step 5: Create Tree from Index")
        print("=" * 60)
        
        tree_sha = write_tree(repo, index)
        print(f"✓ Created tree {tree_sha}")
        
        # Read and display tree
        tree = object_read(repo, tree_sha)
        print(f"\n  Tree contains {len(tree.items)} items:")
        print(f"  {'Name':<20} {'Mode':>6} {'SHA-1':<40}")
        print("  " + "-" * 65)
        for mode, name, sha in tree.items:
            mode_str = f'{mode:o}'
            print(f"  {name:<20} {mode_str:>6} {sha}")
        print()
        
        # Step 6: Create first commit
        print("=" * 60)
        print("Step 6: Create First Commit")
        print("=" * 60)
        
        commit_sha = commit_tree(
            repo,
            tree_sha,
            'Initial commit: Add project files',
            author_name='Demo User',
            author_email='demo@pygit.local'
        )
        print(f"✓ Created commit {commit_sha}")
        
        # Read and display commit
        commit = object_read(repo, commit_sha)
        print(f"\n  Commit details:")
        print(f"    Tree:    {commit.tree}")
        print(f"    Parents: {len(commit.parents)} (initial commit)")
        print(f"    Author:  {commit.author[0]} <{commit.author[1]}>")
        print(f"    Message: {commit.message}")
        print()
        
        # Step 7: Update repository HEAD
        print("=" * 60)
        print("Step 7: Update HEAD")
        print("=" * 60)
        
        # Update the master branch
        ref_path = 'refs/heads/master'
        ref_file = repo.repo_file(ref_path, mkdir=True)
        ref_file.write_text(commit_sha + '\n')
        print(f"✓ Updated refs/heads/master → {commit_sha[:8]}...\n")
        
        # Step 8: Modify a file and create second commit
        print("=" * 60)
        print("Step 8: Modify File and Create Second Commit")
        print("=" * 60)
        
        # Modify README
        readme_path = Path(demo_dir) / 'README.md'
        new_content = b'# My Project\n\nThis is a sample project.\n\n## Features\n- Fast\n- Reliable\n'
        readme_path.write_bytes(new_content)
        print("✓ Modified README.md\n")
        
        # Create new blob and update index
        index = Index(repo)  # Re-read index
        readme_blob = Blob(new_content)
        readme_sha = object_write(repo, readme_blob)
        index.add('README.md', readme_sha)
        
        # Keep other files
        for name, content in [('hello.py', files['hello.py']), ('config.txt', files['config.txt'])]:
            blob = Blob(content)
            blob_sha = object_write(repo, blob)
            index.add(name, blob_sha)
        
        index.write()
        
        # Create tree and commit
        tree_sha2 = write_tree(repo, index)
        commit_sha2 = commit_tree(
            repo,
            tree_sha2,
            'Add project features to README',
            parent=commit_sha,
            author_name='Demo User',
            author_email='demo@pygit.local'
        )
        
        # Update master
        ref_file.write_text(commit_sha2 + '\n')
        print(f"✓ Created commit {commit_sha2[:8]}...\n")
        
        # Step 9: View commit history
        print("=" * 60)
        print("Step 9: Show Commit History")
        print("=" * 60)
        
        current_sha = commit_sha2
        commit_num = 1
        
        while current_sha:
            commit_obj = object_read(repo, current_sha)
            
            print(f"Commit {commit_num}: {current_sha[:8]}...")
            print(f"  Author: {commit_obj.author[0]} <{commit_obj.author[1]}>")
            print(f"  Tree:   {commit_obj.tree[:8]}...")
            print(f"  Message: {commit_obj.message}")
            
            if commit_obj.parents:
                current_sha = commit_obj.parents[0]
                print()
                commit_num += 1
            else:
                break
        
        print()
        
        # Step 10: Summary
        print("=" * 60)
        print("Demo Summary")
        print("=" * 60)
        print(f"✓ Repository created: {repo.gitdir}")
        print(f"✓ Created {len(files)} initial files")
        print(f"✓ Made 2 commits")
        print(f"✓ Current HEAD: {commit_sha2[:8]}...")
        print()
        print("Next steps:")
        print(f"  cd {demo_dir}")
        print(f"  python -m pygit log")
        print(f"  python -m pygit cat-file -p {commit_sha2[:8]}")
        print()
        
    finally:
        # Cleanup
        print("=" * 60)
        print("Cleanup")
        print("=" * 60)
        response = input(f"Delete demo repository at {demo_dir}? (y/n): ")
        if response.lower() == 'y':
            shutil.rmtree(demo_dir)
            print("✓ Cleaned up")
        else:
            print(f"Repository preserved at: {demo_dir}")


if __name__ == '__main__':
    demo()
