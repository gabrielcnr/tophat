"""CLI entry point for TopHat."""

import sys
import threading
import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner
from rich.table import Table

from tophat.config import Config
from tophat.session import SessionManager
from tophat.storage.redis import RedisStorage
from tophat.transfer import TransferManager

app = typer.Typer(
    name="tophat",
    help="Peer-to-peer file & clipboard transfer tool",
    no_args_is_help=True,
)
session_app = typer.Typer(help="Session management commands")
config_app = typer.Typer(help="Configuration commands")
app.add_typer(session_app, name="session")
app.add_typer(config_app, name="config")

console = Console()


def get_storage(redis_url: Optional[str] = None) -> RedisStorage:
    """Get a storage backend instance."""
    config = Config.load()
    url = redis_url or config.redis_url
    return RedisStorage(url)


@app.command()
def send(
    path: Optional[Path] = typer.Argument(
        None,
        help="Path to file or directory to send",
        exists=False,
    ),
    clipboard: bool = typer.Option(
        False,
        "--clipboard",
        "-c",
        help="Send clipboard content instead of a file",
    ),
    encrypt: bool = typer.Option(
        False,
        "--encrypt",
        "-e",
        help="Encrypt the transfer",
    ),
    delete_on_read: bool = typer.Option(
        False,
        "--delete-on-read",
        "-d",
        help="Delete after first receive",
    ),
    redis_url: Optional[str] = typer.Option(
        None,
        "--redis-url",
        envvar="TOPHAT_REDIS_URL",
        help="Redis URL",
    ),
) -> None:
    """Send a file, directory, or clipboard content."""
    # Check for active session
    storage = get_storage(redis_url)
    session_mgr = SessionManager(storage)

    # Check if we have an active session stored
    session_file = Path.home() / ".tophat" / ".session"
    if session_file.exists():
        session_id = session_file.read_text().strip()
        if storage.exists(f"session:{session_id}:meta"):
            # We're in a session
            if session_mgr.join(session_id):
                if clipboard:
                    session_mgr.send_clipboard()
                    console.print("[green]Clipboard sent to session[/green]")
                elif path:
                    code = session_mgr.send_file(path)
                    console.print(f"[green]File queued: {path.name}[/green]")
                else:
                    console.print("[red]Please specify a file or use -c for clipboard[/red]")
                session_mgr.end()
                return

    # One-shot mode
    transfer = TransferManager(storage)

    try:
        if clipboard:
            code = transfer.send_clipboard(encrypt=encrypt, delete_on_read=delete_on_read)
            console.print(f"[bold green]Code:[/bold green] {code}")
            console.print(f"Receiver: [cyan]tophat receive {code}[/cyan]")
        elif path:
            if not path.exists():
                console.print(f"[red]Path not found: {path}[/red]")
                raise typer.Exit(1)

            if path.is_dir():
                code = transfer.send_directory(
                    path,
                    encrypt=encrypt,
                    delete_on_read=delete_on_read,
                )
            else:
                code = transfer.send_file(
                    path,
                    encrypt=encrypt,
                    delete_on_read=delete_on_read,
                )
            console.print(f"[bold green]Code:[/bold green] {code}")
            console.print(f"Receiver: [cyan]tophat receive {code}[/cyan]")
        else:
            console.print("[red]Please specify a file or use -c for clipboard[/red]")
            raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def receive(
    code: Optional[str] = typer.Argument(
        None,
        help="Transfer code to receive",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output directory for files",
    ),
    redis_url: Optional[str] = typer.Option(
        None,
        "--redis-url",
        envvar="TOPHAT_REDIS_URL",
        help="Redis URL",
    ),
) -> None:
    """Receive a transfer using a code."""
    storage = get_storage(redis_url)

    # Check if we have an active session and no code provided
    session_file = Path.home() / ".tophat" / ".session"
    if code is None and session_file.exists():
        session_id = session_file.read_text().strip()
        if storage.exists(f"session:{session_id}:meta"):
            session_mgr = SessionManager(storage)
            if session_mgr.join(session_id):
                result = session_mgr.receive_file(output)
                if result:
                    console.print(f"[green]Received: {result}[/green]")
                else:
                    console.print("[yellow]No files pending[/yellow]")
                session_mgr.end()
                return

    if code is None:
        console.print("[red]Please provide a transfer code[/red]")
        raise typer.Exit(1)

    transfer = TransferManager(storage)

    try:
        # First check metadata to show what we're receiving
        meta = transfer.get_metadata(code)
        if meta:
            type_str = meta.type
            if meta.filename:
                type_str = f"{meta.type} ({meta.filename})"
            console.print(f"Receiving {type_str}...")

        result = transfer.receive(code, output)

        if isinstance(result, Path):
            console.print(f"[green]Saved to: {result}[/green]")
        elif isinstance(result, str):
            console.print("[green]Copied to clipboard[/green]")
            # Show preview
            preview = result[:100] + "..." if len(result) > 100 else result
            console.print(f"[dim]Preview: {preview}[/dim]")
        else:
            console.print("[yellow]Transfer completed[/yellow]")
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


# Session commands


@session_app.command("create")
def session_create(
    redis_url: Optional[str] = typer.Option(
        None,
        "--redis-url",
        envvar="TOPHAT_REDIS_URL",
        help="Redis URL",
    ),
) -> None:
    """Create a new collaboration session."""
    storage = get_storage(redis_url)
    session_mgr = SessionManager(storage)

    peer_joined = threading.Event()
    should_exit = threading.Event()

    def on_peer_joined():
        peer_joined.set()

    def on_clipboard(content: str):
        preview = content[:50] + "..." if len(content) > 50 else content
        console.print(f"\n[green]Clipboard received:[/green] {preview}")

    def on_file(filename: str):
        pending = session_mgr.get_pending_count()
        console.print(f"\n[cyan]File available:[/cyan] {filename} ({pending} pending)")

    session_id = session_mgr.create(
        on_peer_joined=on_peer_joined,
        on_clipboard=on_clipboard,
        on_file=on_file,
    )

    # Store session ID for other commands
    session_dir = Path.home() / ".tophat"
    session_dir.mkdir(parents=True, exist_ok=True)
    session_file = session_dir / ".session"
    session_file.write_text(session_id)

    console.print(f"[bold green]Session:[/bold green] {session_id}")
    console.print("Waiting for peer...")
    console.print("[dim]Press Ctrl+C to end session[/dim]\n")

    try:
        # Wait for peer to join
        while not peer_joined.is_set():
            time.sleep(0.5)

        console.print("[bold green]Connected![/bold green] Clipboard sync active.")
        console.print("Use [cyan]tophat send -c[/cyan] to share clipboard")
        console.print("Use [cyan]tophat send <file>[/cyan] to queue files")
        console.print("Use [cyan]tophat receive[/cyan] to get queued files\n")

        # Keep running until Ctrl+C
        while not should_exit.is_set():
            time.sleep(0.5)

    except KeyboardInterrupt:
        console.print("\n[yellow]Ending session...[/yellow]")
    finally:
        session_mgr.end()
        session_file.unlink(missing_ok=True)


@session_app.command("join")
def session_join(
    session_id: str = typer.Argument(..., help="Session code to join"),
    redis_url: Optional[str] = typer.Option(
        None,
        "--redis-url",
        envvar="TOPHAT_REDIS_URL",
        help="Redis URL",
    ),
) -> None:
    """Join an existing collaboration session."""
    storage = get_storage(redis_url)
    session_mgr = SessionManager(storage)

    def on_clipboard(content: str):
        preview = content[:50] + "..." if len(content) > 50 else content
        console.print(f"\n[green]Clipboard received:[/green] {preview}")

    def on_file(filename: str):
        pending = session_mgr.get_pending_count()
        console.print(f"\n[cyan]File available:[/cyan] {filename} ({pending} pending)")

    if not session_mgr.join(
        session_id,
        on_clipboard=on_clipboard,
        on_file=on_file,
    ):
        console.print(f"[red]Session not found: {session_id}[/red]")
        raise typer.Exit(1)

    # Store session ID for other commands
    session_dir = Path.home() / ".tophat"
    session_dir.mkdir(parents=True, exist_ok=True)
    session_file = session_dir / ".session"
    session_file.write_text(session_id)

    console.print(f"[bold green]Joined session:[/bold green] {session_id}")
    console.print("[bold green]Connected![/bold green] Clipboard sync active.")
    console.print("Use [cyan]tophat send -c[/cyan] to share clipboard")
    console.print("Use [cyan]tophat send <file>[/cyan] to queue files")
    console.print("Use [cyan]tophat receive[/cyan] to get queued files\n")
    console.print("[dim]Press Ctrl+C to end session[/dim]\n")

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        console.print("\n[yellow]Leaving session...[/yellow]")
    finally:
        session_mgr.end()
        session_file.unlink(missing_ok=True)


@session_app.command("status")
def session_status(
    redis_url: Optional[str] = typer.Option(
        None,
        "--redis-url",
        envvar="TOPHAT_REDIS_URL",
        help="Redis URL",
    ),
) -> None:
    """Show current session status."""
    session_file = Path.home() / ".tophat" / ".session"

    if not session_file.exists():
        console.print("[yellow]No active session[/yellow]")
        raise typer.Exit(0)

    session_id = session_file.read_text().strip()
    storage = get_storage(redis_url)

    if not storage.exists(f"session:{session_id}:meta"):
        console.print("[yellow]Session expired or ended[/yellow]")
        session_file.unlink(missing_ok=True)
        raise typer.Exit(0)

    session_mgr = SessionManager(storage)
    if not session_mgr.join(session_id):
        console.print("[yellow]Could not rejoin session[/yellow]")
        raise typer.Exit(1)

    pending = session_mgr.get_pending_count()
    console.print(f"[bold]Session:[/bold] {session_id}")
    console.print(f"[bold]Pending files:[/bold] {pending}")
    session_mgr.end()


@session_app.command("end")
def session_end() -> None:
    """End the current session."""
    session_file = Path.home() / ".tophat" / ".session"

    if session_file.exists():
        session_file.unlink()
        console.print("[green]Session ended[/green]")
    else:
        console.print("[yellow]No active session[/yellow]")


# Config commands


@config_app.command("show")
def config_show() -> None:
    """Show current configuration."""
    config = Config.load()

    table = Table(title="TopHat Configuration")
    table.add_column("Key", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("redis_url", config.redis_url)
    table.add_row("ttl", str(config.ttl))
    table.add_row("chunk_size", str(config.chunk_size))

    console.print(table)


@config_app.command("set")
def config_set(
    key: str = typer.Argument(..., help="Configuration key"),
    value: str = typer.Argument(..., help="Configuration value"),
) -> None:
    """Set a configuration value."""
    config = Config.load()

    try:
        config.set(key, value)
        config.save()
        console.print(f"[green]Set {key} = {value}[/green]")
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@config_app.command("get")
def config_get(
    key: str = typer.Argument(..., help="Configuration key"),
) -> None:
    """Get a configuration value."""
    config = Config.load()

    try:
        value = config.get(key)
        console.print(value)
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
