def main() -> None:
    """The `marketplace` console script: serve the API (HOST / PORT, default 127.0.0.1:8000)."""
    from marketplace.main.run import run

    run()
