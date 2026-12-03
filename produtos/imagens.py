"""Redução das fotos dos produtos.

As fotos vinham como PNG de 2048x2048 (~8 MB cada). Na tela elas aparecem no
máximo com uns 300 px de largura, então guardamos uma versão WebP de até
800 px de lado: fica com ~130 KB, carrega rápido e cabe em qualquer hospedagem.
"""
import io
import os

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

LADO_MAXIMO = 800       # px — maior lado da foto guardada
QUALIDADE_WEBP = 82     # 0-100; 82 não mostra perda visível em foto de lanche
EXTENSAO = '.webp'


def precisa_otimizar(nome_arquivo):
    """Já é WebP? Então foi otimizada antes (ou nasceu assim)."""
    return not (nome_arquivo or '').lower().endswith(EXTENSAO)


def otimizar_imagem(arquivo, nome_original):
    """Recebe um arquivo de imagem aberto e devolve um ContentFile em WebP,
    com no máximo LADO_MAXIMO px de lado, com o mesmo nome base.
    - corrige a rotação de foto tirada no celular (EXIF);
    - mantém transparência quando a imagem tem."""
    with Image.open(arquivo) as im:
        im = ImageOps.exif_transpose(im)
        tem_transparencia = im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info)
        im = im.convert('RGBA' if tem_transparencia else 'RGB')
        im.thumbnail((LADO_MAXIMO, LADO_MAXIMO), Image.LANCZOS)
        saida = io.BytesIO()
        im.save(saida, 'WEBP', quality=QUALIDADE_WEBP, method=6)

    base = os.path.splitext(os.path.basename(nome_original))[0]
    return ContentFile(saida.getvalue(), name=base + EXTENSAO)
