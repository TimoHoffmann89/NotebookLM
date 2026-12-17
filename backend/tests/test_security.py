from app.core.security import (
    DUMMY_HASH,
    generate_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hash_is_argon2id_and_not_plaintext() -> None:
    password_hash = hash_password("correct horse battery")

    assert password_hash.startswith("$argon2id$")
    assert "correct horse battery" not in password_hash


def test_verify_password_accepts_only_the_right_password() -> None:
    password_hash = hash_password("correct horse battery")

    assert verify_password(password_hash, "correct horse battery")
    assert not verify_password(password_hash, "wrong password")


def test_verify_password_rejects_malformed_hash() -> None:
    assert not verify_password("not-a-hash", "whatever")


def test_dummy_hash_never_matches() -> None:
    assert not verify_password(DUMMY_HASH, "")


def test_tokens_are_unique_and_hash_is_deterministic() -> None:
    first, second = generate_token(), generate_token()

    assert first != second
    assert hash_token(first) == hash_token(first)
    assert hash_token(first) != hash_token(second)
    assert first not in hash_token(first)
    assert len(hash_token(first)) == 64
