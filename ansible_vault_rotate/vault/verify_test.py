import unittest

from ansible.parsing.vault import VaultLib, VaultSecret

from .verify import assert_plaintext_unchanged, PlaintextMismatchError


def vault(plaintext: bytes, passphrase: str, label: str = "default") -> str:
    return VaultLib([(label, VaultSecret(passphrase.encode()))]) \
        .encrypt(plaintext).decode()


class AssertPlaintextUnchangedTest(unittest.TestCase):
    def test_passes_when_the_secret_survives(self):
        old = vault(b"hunter2\n", "old")
        new = vault(b"hunter2\n", "new")
        assert_plaintext_unchanged(old, new, None, "old", "new")

    def test_passes_for_a_labeled_secret(self):
        old = vault(b"hunter2\n", "old", "dev")
        new = vault(b"hunter2\n", "new", "dev")
        assert_plaintext_unchanged(old, new, "dev", "old", "new")

    def test_raises_when_the_secret_changed(self):
        old = vault(b"hunter2\n", "old")
        new = vault(b"something else\n", "new")
        with self.assertRaises(PlaintextMismatchError) as caught:
            assert_plaintext_unchanged(old, new, None, "old", "new")
        self.assertIn("does not match the original", str(caught.exception))

    def test_raises_when_the_secret_is_truncated(self):
        old = vault(b"hunter2\n", "old")
        new = vault(b"hunter\n", "new")
        with self.assertRaises(PlaintextMismatchError):
            assert_plaintext_unchanged(old, new, None, "old", "new")

    def test_the_message_never_carries_the_secret(self):
        secret = b"correct-horse-battery-staple"
        old = vault(secret, "old")
        new = vault(b"wrong", "new")
        with self.assertRaises(PlaintextMismatchError) as caught:
            assert_plaintext_unchanged(old, new, None, "old", "new")
        message = str(caught.exception)
        self.assertNotIn("correct-horse-battery-staple", message)
        self.assertNotIn("wrong", message)

    def test_is_not_swallowed_as_a_decryption_failure(self):
        """
        rekey_file skips AnsibleError whose message says "Decryption failed",
        which is how a secret under another passphrase is passed over. A
        mismatch must not be worded so that it takes that path.
        """
        old = vault(b"a\n", "old")
        new = vault(b"b\n", "new")
        with self.assertRaises(PlaintextMismatchError) as caught:
            assert_plaintext_unchanged(old, new, None, "old", "new")
        self.assertNotIn("Decryption failed", str(caught.exception))
