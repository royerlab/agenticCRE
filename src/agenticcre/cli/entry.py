"""
Alternate CLI entry point (delegates to main.py).

For standalone usage: python -m agenticcre.cli.entry
"""
from agenticcre.cli.main import cli

if __name__ == "__main__":
    cli()
