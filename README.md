# TopHat

A peer-to-peer file & clipboard transfer tool. Share files and clipboard content between computers using human-readable codes like `brave-tiger-moon`.

## Installation

```bash
# Using pip
pip install tophat

# Using uv
uv pip install tophat

# Using pixi (global)
pixi global install tophat
```

## Quick Start

```bash
# Start a Redis server (required)
docker run -d -p 6379:6379 redis:alpine

# Send a file
tophat send myfile.txt
# Output: Code: brave-tiger-moon

# On another computer, receive it
tophat receive brave-tiger-moon
```

## Usage

### One-Shot Mode

#### Send Files

```bash
# Send a single file
tophat send document.pdf

# Send with encryption (uses the code as the key)
tophat send secret.txt --encrypt

# Send with auto-delete after first download
tophat send sensitive.pdf --delete-on-read

# Combine options
tophat send private.doc --encrypt --delete-on-read
```

#### Send Directories

```bash
# Send an entire directory (automatically archived)
tophat send ./my-project/
```

#### Send Clipboard

```bash
# Send current clipboard content
tophat send -c

# Encrypted clipboard
tophat send -c --encrypt
```

#### Receive

```bash
# Receive any transfer (auto-detects type)
tophat receive brave-tiger-moon

# Save to specific directory
tophat receive brave-tiger-moon -o ./downloads/
```

The receiver automatically handles the transfer type:
- **Files**: Saved to current directory (or `-o` path)
- **Directories**: Extracted to current directory
- **Clipboard**: Copied directly to your clipboard

### Session Mode

Session mode enables real-time collaboration between two peers with automatic clipboard sync.

#### Start a Session

```bash
# Peer A: Create a session
tophat session create
# Output: Session: rocket-banana-moon
#         Waiting for peer...

# Peer B: Join the session
tophat session join rocket-banana-moon
# Both see: Connected! Clipboard sync active.
```

#### Share Clipboard (Real-time)

```bash
# Copy something to clipboard, then:
tophat send -c
# The other peer's clipboard is instantly updated!
```

#### Share Files (Queued)

```bash
# Send files to the queue
tophat send report.pdf
tophat send ./src/

# Other peer receives them
tophat receive  # Downloads next file in queue
```

#### Session Management

```bash
# Check session status
tophat session status

# End the session
tophat session end
```

## Configuration

Configuration is stored in `~/.tophat/config.toml`.

```bash
# Show current config
tophat config show

# Set Redis URL
tophat config set redis_url redis://myserver:6379

# Get a specific value
tophat config get redis_url
```

### Configuration Options

| Key | Default | Description |
|-----|---------|-------------|
| `redis_url` | `redis://localhost:6379` | Redis server URL |
| `ttl` | `3600` | Transfer expiry time (seconds) |
| `chunk_size` | `1048576` | Chunk size for large files (bytes) |

### Environment Variables

Environment variables override config file settings:

```bash
export TOPHAT_REDIS_URL=redis://myserver:6379
```

### CLI Flags

CLI flags override everything:

```bash
tophat send file.txt --redis-url redis://other:6379
```

## Examples

### Share a Password Securely

```bash
# Copy password to clipboard, then:
tophat send -c --encrypt --delete-on-read
# Share the code verbally or via secure channel
```

### Transfer Project Files

```bash
# Sender
tophat send ./my-project/
# Code: calm-forest-bright

# Receiver
tophat receive calm-forest-bright
# Extracts to ./my-project/
```

### Pair Programming Session

```bash
# Developer A
tophat session create
# Session: swift-crane-gold

# Developer B
tophat session join swift-crane-gold

# Now both can share clipboard snippets instantly:
# Copy code, run: tophat send -c
# Other dev can paste immediately!

# Share files when needed:
tophat send utils.py
```

## Requirements

- Python 3.10+
- Redis server (local or remote)

## How It Works

1. **Code Generation**: Creates memorable 3-word codes like `brave-tiger-moon`
2. **Compression**: All data is gzip-compressed before storage
3. **Encryption** (optional): Uses Fernet (AES-128-CBC + HMAC) with key derived from the code
4. **Chunking**: Large files are split into 1MB chunks for reliable transfer
5. **Storage**: Data is stored in Redis with automatic expiry (default: 1 hour)

## License

MIT
