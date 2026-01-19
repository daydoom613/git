"""
Repository class: Handles repository initialization and configuration.
Phase 1: Base Repository Class
"""

import os
from pathlib import Path
from configparser import ConfigParser
from typing import Optional


class Repository:
    """Represents a Git repository."""

    def __init__(self, root: str, force: bool = False):
        """
        Initialize or open an existing repository.
        
        Args:
            root: Path to the repository root directory
            force: If True, allow initialization in non-empty directory
        """
        self.worktree = Path(root).resolve()
        self.gitdir = self.worktree / '.git'
        self.force = force

    def repo_file(self, *path: str, mkdir: bool = False) -> Path:
        """
        Safely generate a path inside .git directory.
        
        Args:
            path: Path components inside .git
            mkdir: If True, create parent directories if they don't exist
            
        Returns:
            Path object pointing to the file inside .git
        """
        result = self.gitdir.joinpath(*path)

        if mkdir:
            result.parent.mkdir(parents=True, exist_ok=True)

        return result

    def repo_dir(self, *path: str, mkdir: bool = True) -> Path:
        """
        Safely generate a directory path inside .git.
        
        Args:
            path: Path components inside .git
            mkdir: If True, create the directory if it doesn't exist
            
        Returns:
            Path object pointing to the directory inside .git
        """
        result = self.repo_file(*path, mkdir=False)

        if mkdir:
            result.mkdir(parents=True, exist_ok=True)

        return result

    def read_config(self) -> ConfigParser:
        """
        Read the Git configuration file.
        
        Returns:
            ConfigParser object with the contents of .git/config
        """
        config = ConfigParser()
        config_file = self.repo_file('config')

        if config_file.exists():
            config.read(config_file)

        return config

    def write_config(self, config: ConfigParser) -> None:
        """
        Write the Git configuration file.
        
        Args:
            config: ConfigParser object to write
        """
        with open(self.repo_file('config'), 'w') as f:
            config.write(f)

    @staticmethod
    def create(path: str, force: bool = False) -> 'Repository':
        """
        Create a new repository at the given path.
        
        Args:
            path: Directory where the repository will be created
            force: If True, allow creation in non-empty directory
            
        Returns:
            Repository object representing the new repository
        """
        repo = Repository(path, force)

        # Check if directory exists and is not empty
        if repo.worktree.exists() and list(repo.worktree.iterdir()):
            if not force:
                raise Exception(f"Directory {repo.worktree} already exists and is not empty")
        else:
            repo.worktree.mkdir(parents=True, exist_ok=True)

        # Create .git subdirectories
        repo.repo_dir('objects', mkdir=True)
        repo.repo_dir('objects', 'info', mkdir=True)
        repo.repo_dir('objects', 'pack', mkdir=True)
        repo.repo_dir('refs', mkdir=True)
        repo.repo_dir('refs', 'heads', mkdir=True)
        repo.repo_dir('refs', 'tags', mkdir=True)

        # Create HEAD file (pointing to unborn master branch)
        head_path = repo.repo_file('HEAD')
        head_path.write_text('ref: refs/heads/master\n')

        # Create config file
        config = ConfigParser()
        config['core'] = {
            'repositoryformatversion': '0',
            'filemode': 'true',
            'bare': 'false',
            'logallrefupdates': 'true'
        }
        repo.write_config(config)

        # Create description file for GitWeb
        description_path = repo.repo_file('description')
        description_path.write_text('Unnamed repository; edit this file \'description\' to name the repository.\n')

        return repo

    @staticmethod
    def find(start: str = '.') -> 'Repository':
        """
        Find an existing Git repository by searching upward from start path.
        
        Args:
            start: Starting directory for search
            
        Returns:
            Repository object representing the found repository
            
        Raises:
            Exception: If no .git directory is found
        """
        start_path = Path(start).resolve()

        # Search upward until we find .git
        current = start_path
        while True:
            gitdir = current / '.git'
            if gitdir.is_dir():
                repo = Repository(current)
                return repo

            parent = current.parent
            if parent == current:
                # Reached filesystem root
                raise Exception(f"No git repository found starting from {start_path}")

            current = parent
