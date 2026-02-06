"""Configuration management for TopHat."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

try:
    import tomllib
except ImportError:
    import tomli as tomllib

import tomllib


@dataclass
class Config:
    """TopHat configuration."""

    redis_url: str = "redis://localhost:6379"
    ttl: int = 3600
    chunk_size: int = 1024 * 1024

    @classmethod
    def load(cls) -> "Config":
        """Load configuration from file, env vars, with defaults.

        Priority: env vars > config file > defaults
        """
        config = cls()

        # Load from config file
        config_path = Path.home() / ".tophat" / "config.toml"
        if config_path.exists():
            with open(config_path, "rb") as f:
                file_config = tomllib.load(f)
                if "redis_url" in file_config:
                    config.redis_url = file_config["redis_url"]
                if "ttl" in file_config:
                    config.ttl = file_config["ttl"]
                if "chunk_size" in file_config:
                    config.chunk_size = file_config["chunk_size"]

        # Override with environment variables
        if "TOPHAT_REDIS_URL" in os.environ:
            config.redis_url = os.environ["TOPHAT_REDIS_URL"]
        if "TOPHAT_TTL" in os.environ:
            config.ttl = int(os.environ["TOPHAT_TTL"])
        if "TOPHAT_CHUNK_SIZE" in os.environ:
            config.chunk_size = int(os.environ["TOPHAT_CHUNK_SIZE"])

        return config

    def save(self) -> None:
        """Save configuration to file."""
        config_dir = Path.home() / ".tophat"
        config_dir.mkdir(parents=True, exist_ok=True)

        config_path = config_dir / "config.toml"
        with open(config_path, "w") as f:
            f.write(f'redis_url = "{self.redis_url}"\n')
            f.write(f"ttl = {self.ttl}\n")
            f.write(f"chunk_size = {self.chunk_size}\n")

    def set(self, key: str, value: Any) -> None:
        """Set a configuration value.

        Args:
            key: Configuration key.
            value: Configuration value.

        Raises:
            ValueError: If the key is unknown.
        """
        if key == "redis_url":
            self.redis_url = str(value)
        elif key == "ttl":
            self.ttl = int(value)
        elif key == "chunk_size":
            self.chunk_size = int(value)
        else:
            raise ValueError(f"Unknown configuration key: {key}")

    def get(self, key: str) -> Any:
        """Get a configuration value.

        Args:
            key: Configuration key.

        Returns:
            The configuration value.

        Raises:
            ValueError: If the key is unknown.
        """
        if key == "redis_url":
            return self.redis_url
        elif key == "ttl":
            return self.ttl
        elif key == "chunk_size":
            return self.chunk_size
        else:
            raise ValueError(f"Unknown configuration key: {key}")
