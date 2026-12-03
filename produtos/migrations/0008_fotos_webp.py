"""As fotos dos produtos foram reduzidas de PNG (~8 MB) para WebP (~130 KB) e os
PNGs saíram da pasta media. Esta migration acerta o CADASTRO em qualquer banco
(o do GitHub, um backup antigo, o da lanchonete): se o produto aponta para
"X.png" que não existe mais e "X.webp" existe, passa a apontar para o .webp.

Não converte nem apaga arquivo nenhum (isso é o `manage.py otimizar_fotos`).
É segura de rodar em qualquer banco: se não achar o .webp, não mexe.
"""
import os

from django.core.files.storage import default_storage
from django.db import migrations


def apontar_para_webp(apps, schema_editor):
    Produto = apps.get_model('produtos', 'Produto')
    for prod in Produto.objects.exclude(foto='').exclude(foto__isnull=True):
        nome = prod.foto.name if hasattr(prod.foto, 'name') else str(prod.foto)
        if not nome or nome.lower().endswith('.webp') or default_storage.exists(nome):
            continue
        webp = os.path.splitext(nome)[0] + '.webp'
        if default_storage.exists(webp):
            Produto.objects.filter(pk=prod.pk).update(foto=webp)


class Migration(migrations.Migration):

    dependencies = [
        ('produtos', '0007_alter_produto_categoria'),
    ]

    operations = [
        migrations.RunPython(apontar_para_webp, migrations.RunPython.noop),
    ]
