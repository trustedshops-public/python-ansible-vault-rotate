import typing

from ansible.parsing.vault import VaultLib, VaultSecret
from ansible.parsing.dataloader import DataLoader


def create_vault_secret(passphrase: str) -> VaultSecret:
    return VaultSecret(passphrase.encode())


def create_vault_lib(label: typing.Union[str, None], passphrase: str) -> VaultLib:
    return VaultLib([
        (label if label is not None else "default", create_vault_secret(passphrase))
    ])


def register_vault_secrets(secrets: list) -> None:
    """
    Make secrets reachable from ansible-core's ambient vault context.

    Since ansible-core 2.19 a vaulted value loaded through DataLoader comes
    back as a proxy that decrypts on first use, and that deferred decryption
    reads VaultSecretsContext rather than the secrets given to the loader.
    So set_vault_secrets alone no longer decrypts anything, and the failure
    surfaces at attribute access as

        ReferenceError: A required VaultSecretsContext context is not active

    rather than at load, well away from the call that was short a secret.

    The context is process-global and initialize() refuses a second call, so
    it cannot be opened per invocation. Registering additively suits it
    better anyway: VaultLib tries each secret in turn, so appending ours
    leaves any already registered working, and several passphrases can be
    live at once - which is the whole point of a tool that holds two.

    Older ansible-core has no such context and decrypts during the load, so
    there is nothing to register.
    """
    try:
        from ansible.parsing.vault import VaultSecretsContext
    except ImportError:
        return

    context = VaultSecretsContext.current(optional=True)
    if context is None:
        VaultSecretsContext.initialize(VaultSecretsContext(list(secrets)))
        return

    for secret in secrets:
        if secret not in context.secrets:
            context.secrets.append(secret)


def load_with_vault(path: str, vault_label: str, passphrase: str) -> dict:
    secrets = [(vault_label, create_vault_secret(passphrase))]
    register_vault_secrets(secrets)
    loader = DataLoader()
    loader.set_vault_secrets(secrets)
    return loader.load_from_file(path)
