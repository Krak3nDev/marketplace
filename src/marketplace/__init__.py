"""Marketplace API. Entry point: `marketplace <command>` (`marketplace.main.cli`).

Nothing else is defined here on purpose: a name in this module shadows a subpackage of the same name while
logging.json is applied (`marketplace.main` was once a function here, and `uvicorn --log-config` could not resolve
`marketplace.main.log`).
"""
