"""Django file storage that keeps files in the StoredFile table.

Vercel functions have no persistent disk, so product photos (from the seed
and from the bot) are stored in the database and served by /files/<name>.
"""
import mimetypes

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    def _model(self):
        from .models import StoredFile
        return StoredFile

    def _open(self, name, mode="rb"):
        return ContentFile(bytes(self._model().objects.get(name=name).content), name=name)

    def _save(self, name, content):
        content.seek(0)
        data = content.read()
        ctype = getattr(content, "content_type", None) or mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._model().objects.create(name=name, content=data, content_type=ctype)
        return name

    def exists(self, name):
        return self._model().objects.filter(name=name).exists()

    def delete(self, name):
        self._model().objects.filter(name=name).delete()

    def size(self, name):
        return len(self._model().objects.get(name=name).content)

    def url(self, name):
        return f"/files/{name}"
