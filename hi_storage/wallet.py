"""Entradas privadas del monitor, exclusivamente en la colección predeterminada."""
import json
import time
from .providers.transport import Failure


class Wallet:
    def __init__(self, account, cancel, *, interactive=False):
        try:
            import gi
            gi.require_version("Secret", "1")
            from gi.repository import Secret
            self.api = Secret
            self.cancel = cancel
            self.schema = Secret.Schema.new("es.huelvainformatica.StorageMonitor",
                                             Secret.SchemaFlags.NONE,
                                             {"connection": Secret.SchemaAttributeType.STRING})
            self.attrs = {"connection": account}
            service = Secret.Service.get_sync(Secret.ServiceFlags.OPEN_SESSION, cancel)
            if service.get_session_algorithms() in (None, "", "plain"):
                raise Failure("wallet")
            self.collection = Secret.Collection.for_alias_sync(
                service, Secret.COLLECTION_DEFAULT, Secret.CollectionFlags.NONE, cancel)
            if self.collection.get_locked() and interactive:
                service.unlock_sync([self.collection], cancel)
            if self.collection.get_locked():
                raise Failure("wallet")
        except Exception:
            raise Failure("wallet") from None

    def items(self):
        return self.collection.search_sync(self.schema, self.attrs,
                                           self.api.SearchFlags.ALL, self.cancel)

    def read(self):
        try:
            # Una búsqueda vacía al iniciar la sesión no demuestra revocación.
            for delay in (0, .4, 1.2):
                if delay:
                    time.sleep(delay)
                if self.cancel.is_cancelled():
                    break
                matches = self.items()
                if matches:
                    matches[0].load_secret_sync(self.cancel)
                    return json.loads(matches[0].get_secret().get_text())
        except Exception:
            raise Failure("wallet") from None
        raise Failure("wallet")

    def write(self, data):
        try:
            encoded = json.dumps(data, ensure_ascii=True)
            value = self.api.Value.new(encoded, len(encoded), "text/plain")
            self.api.Item.create_sync(self.collection, self.schema, self.attrs,
                                      "HI Storage Monitor", value,
                                      self.api.ItemCreateFlags.REPLACE, self.cancel)
        except Exception:
            raise Failure("wallet") from None

    def clear(self):
        try:
            for item in self.items():
                if not item.delete_sync(self.cancel):
                    raise Failure("wallet")
        except Exception:
            raise Failure("wallet") from None
