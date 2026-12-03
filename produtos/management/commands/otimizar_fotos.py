"""
Reduz as fotos dos produtos que já estão cadastradas (PNG de ~8 MB) para WebP de
até 800 px (~130 KB) e aponta o cadastro para a foto nova. Opcionalmente apaga da
pasta media/produtos os arquivos que nenhum produto usa (cópias e sobras).

Funciona em QUALQUER banco (o desta pasta, o do GitHub ou um backup antigo):
se o cadastro aponta para "X.png" e esse arquivo já não existe mas "X.webp"
existe, só corrige o cadastro.

    python manage.py otimizar_fotos                         (só mostra, não grava)
    python manage.py otimizar_fotos --sim                   (converte as fotos)
    python manage.py otimizar_fotos --sim --limpar-sobras   (converte e apaga sobras)
"""
import os

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from produtos.imagens import EXTENSAO, otimizar_imagem, precisa_otimizar
from produtos.models import Produto

PASTA = 'produtos'


def _mb(n):
    return f"{n / 1_000_000:.1f} MB"


def _tamanho(nome):
    try:
        return default_storage.size(nome)
    except OSError:
        return 0


class Command(BaseCommand):
    help = "Reduz as fotos dos produtos para WebP de até 800 px e (opcional) apaga as sobras."

    def add_arguments(self, parser):
        parser.add_argument('--sim', action='store_true', help="Grava de verdade (sem isso só mostra).")
        parser.add_argument('--limpar-sobras', action='store_true',
                            help="Apaga de media/produtos os arquivos que nenhum produto usa.")

    def handle(self, *args, **opts):
        gravar = opts['sim']
        antes = depois = 0
        convertidas = repontadas = 0

        for prod in Produto.objects.exclude(foto='').exclude(foto__isnull=True).order_by('id'):
            nome = prod.foto.name
            if not precisa_otimizar(nome):
                continue  # já está em WebP

            if not default_storage.exists(nome):
                # Arquivo antigo sumiu: se a versão WebP já existe (outro banco já
                # converteu), só aponta o cadastro para ela.
                webp = os.path.splitext(nome)[0] + EXTENSAO
                if default_storage.exists(webp):
                    self.stdout.write(f"  repontar  {prod.nome}: {nome} -> {webp}")
                    if gravar:
                        Produto.objects.filter(pk=prod.pk).update(foto=webp)
                    repontadas += 1
                else:
                    self.stdout.write(self.style.WARNING(f"  SEM ARQUIVO  {prod.nome}: {nome}"))
                continue

            tam_antes = _tamanho(nome)
            with default_storage.open(nome, 'rb') as f:
                otimizada = otimizar_imagem(f, nome)
            tam_depois = otimizada.size
            antes += tam_antes
            depois += tam_depois
            convertidas += 1
            self.stdout.write(f"  converter {prod.nome}: {nome} ({_mb(tam_antes)} -> {_mb(tam_depois)})")

            if gravar:
                destino = os.path.splitext(nome)[0] + EXTENSAO
                if default_storage.exists(destino):
                    default_storage.delete(destino)
                novo = default_storage.save(destino, otimizada)
                # .update() em vez de .save(): não dispara a reconversão do save()
                Produto.objects.filter(pk=prod.pk).update(foto=novo)
                if not Produto.objects.filter(foto=nome).exists():
                    default_storage.delete(nome)

        self.stdout.write(
            f"\nFotos convertidas: {convertidas} ({_mb(antes)} -> {_mb(depois)}); cadastros repontados: {repontadas}."
        )

        if opts['limpar_sobras']:
            usados = set(Produto.objects.exclude(foto='').values_list('foto', flat=True))
            if not gravar:
                # Simulação: as fotos que seriam convertidas passam a usar o nome .webp.
                usados |= {os.path.splitext(u)[0] + EXTENSAO for u in usados}
            _, arquivos = default_storage.listdir(PASTA)
            sobras = [f"{PASTA}/{a}" for a in arquivos
                      if not a.startswith('.') and f"{PASTA}/{a}" not in usados]
            total = sum(_tamanho(s) for s in sobras)
            for s in sorted(sobras):
                self.stdout.write(f"  apagar sobra  {s}")
                if gravar:
                    default_storage.delete(s)
            self.stdout.write(f"Sobras: {len(sobras)} arquivo(s), {_mb(total)}.")

        if not gravar:
            self.stdout.write(self.style.WARNING("\nNada foi gravado. Rode de novo com --sim para aplicar."))
