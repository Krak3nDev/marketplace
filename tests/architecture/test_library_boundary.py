"""Rule 11: the extracted library (packages/password-hashing, adr/0019) does not know the application, and its base
modules do not know its implementations."""

import pytest

from tests.architecture.ast_rules import LIBRARY_ADAPTERS, library_files, library_import_violations

LIBRARIES = [(library, path, file.read_text()) for library, path, file in library_files()]


def test_libraries_are_found() -> None:
    # guards against the rule silently checking nothing (a moved or renamed package)
    assert {library for library, _, _ in LIBRARIES} == set(LIBRARY_ADAPTERS)
    assert {path for _, path, _ in LIBRARIES} >= {"__init__.py", "contract.py", "hasher.py", "bcrypt_algorithm.py"}


def test_libraries_import_neither_the_application_nor_implementations_in_their_base() -> None:
    found = [
        violation
        for library, path, source in LIBRARIES
        for violation in library_import_violations(source=source, path=path, library=library)
    ]
    assert not found, "\n".join(str(violation) for violation in found)


@pytest.mark.parametrize(
    ("path", "source", "caught"),
    [
        ("hasher.py", "from marketplace.domain.entities.user.hasher import PasswordHasher\n", True),
        ("bcrypt_algorithm.py", "import marketplace.infrastructure.hasher\n", True),  # adapters neither
        ("hasher.py", "import bcrypt\n", True),
        ("contract.py", "from sqlalchemy.ext.asyncio import AsyncSession\n", True),
        ("bcrypt_algorithm.py", "import bcrypt\n", False),
        ("hasher.py", "import asyncio\nfrom concurrent.futures import Executor\n", False),
        ("hasher.py", "from password_hashing.contract import HashAlgorithm\n", False),
        ("hasher.py", "from .contract import HashAlgorithm\n", False),
    ],
)
def test_library_rule_examples(path: str, source: str, caught: bool) -> None:
    assert bool(library_import_violations(source=source, path=path, library="password_hashing")) is caught
