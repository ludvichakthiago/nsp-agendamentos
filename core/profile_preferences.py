"""Preferências locais de apresentação; não altera identidade nem permissões do AD."""
from io import BytesIO
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import User
from .services import admin_only, audit


def normalize_avatar(upload, banner=False):
    if upload.size > 800 * 1024:
        raise ValidationError('A imagem enviada deve ter no máximo 800 KB. Use o recorte para reduzir antes de salvar.')
    try:
        raw = upload.read(800 * 1024 + 1)
        if len(raw) > 800 * 1024:
            raise ValueError
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as image:
                if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 12_000_000:
                    raise ValueError
                image.seek(0)
                image.load()
                oriented = ImageOps.exif_transpose(image).convert('RGBA')
                thumb = ImageOps.fit(oriented, (1200, 400) if banner else (256, 256), method=Image.Resampling.LANCZOS)
                canvas = Image.new('RGB', thumb.size, '#1D2E4F')
                canvas.paste(thumb, mask=thumb.getchannel('A'))
                output = BytesIO()
                canvas.save(output, format='JPEG', quality=85)
                return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError('Envie uma foto JPEG, PNG ou WebP válida, com até 12 milhões de pixels.') from None


@transaction.atomic
def update_preferences(actor, name, avatar=None, remove=False, banner=None, remove_banner=False):
    admin_only(actor)
    account = User.objects.select_for_update().get(pk=actor.pk)
    previous_name = account.preferred_name
    account.preferred_name = name.strip()
    if avatar is not None:
        account.avatar = avatar
    elif remove:
        account.avatar = b''
    if banner is not None:
        account.banner = banner
    elif remove_banner:
        account.banner = b''
    account.save(update_fields=['preferred_name', 'avatar', 'banner'])
    audit(actor, account, 'profile_updated', changes={
        'preferred_name': {'before': previous_name, 'after': account.preferred_name},
        'photo_changed': avatar is not None or remove,
        'banner_changed': banner is not None or remove_banner})
    return account
