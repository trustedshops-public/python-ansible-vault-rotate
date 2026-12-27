import typing
from hashlib import sha256

from ansible.errors import AnsibleError

from .util import create_vault_lib


class PlaintextMismatchError(AnsibleError):
    """
    Raised when a rekeyed secret no longer decrypts to what it held before.

    Deliberately not worded as a decryption failure: rekey_file in file.py
    swallows AnsibleError whose message contains "Decryption failed", because
    that is how it skips secrets belonging to another passphrase. A mismatch
    must never take that path.
    """


def _fingerprint(plaintext: bytes) -> str:
    """
    A short digest, so a mismatch can be reported without printing a secret.
    """
    return sha256(plaintext).hexdigest()[:16]


def assert_plaintext_unchanged(old_vaulted: str,
                               new_vaulted: str,
                               label: typing.Union[str, None],
                               old_passphrase: str,
                               new_passphrase: str) -> None:
    """
    Check that a rekeyed secret still holds exactly what it held before.

    Rotation rewrites every secret in place, so a fault that alters one is
    silent by construction: the file still parses, the new passphrase still
    opens it, and the value inside is wrong. Nothing downstream can tell,
    because nothing downstream knows what the value used to be. This is the
    only point in the process where both passphrases are in hand and the
    comparison can still be made.

    :param old_vaulted: The vaulted text as it was, without indentation
    :param new_vaulted: The vaulted text as rekeyed, without indentation
    :param label: Vault id the secret is encrypted under, if any
    :param old_passphrase: Passphrase the old text is encrypted with
    :param new_passphrase: Passphrase the new text is encrypted with
    :raises PlaintextMismatchError: If the two do not decrypt alike
    """
    was = create_vault_lib(label, old_passphrase).decrypt(old_vaulted.encode())
    now = create_vault_lib(label, new_passphrase).decrypt(new_vaulted.encode())

    if was != now:
        raise PlaintextMismatchError(
            "Rekeyed secret does not match the original: was %d bytes (%s), "
            "now %d bytes (%s). The file has NOT been written. Nothing is "
            "lost - the source is untouched - but do not re-run until the "
            "cause is understood."
            % (len(was), _fingerprint(was), len(now), _fingerprint(now))
        )
