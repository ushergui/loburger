from decimal import Decimal

from django.test import TestCase

from produtos.models import Ingrediente, Produto, FichaTecnicaItem, PrecoCanal
from vendas.models import CanalVenda, ConfiguracaoFinanceira, Pedido, PedidoItem


class ComboComposicaoTests(TestCase):
    def setUp(self):
        ConfiguracaoFinanceira.get_solo()
        self.canal = CanalVenda.objects.create(nome='iFood', taxa_comissao=Decimal('0'), taxa_online=Decimal('0'))

        self.pao = Ingrediente.objects.create(nome='PAO', unidade_medida='un', unidade_compra='un',
                                              custo_unitario=Decimal('1.00'), estoque_atual=Decimal('100'))
        self.batata_ing = Ingrediente.objects.create(nome='BATATA', unidade_medida='g', unidade_compra='kg',
                                                     custo_unitario=Decimal('0.01'), estoque_atual=Decimal('5000'))

        self.lanche = Produto.objects.create(nome='X Burguer', categoria='BURGER')
        FichaTecnicaItem.objects.create(produto=self.lanche, ingrediente=self.pao, quantidade=Decimal('1'))

        self.batata = Produto.objects.create(nome='Batata', categoria='ACOMPANHAMENTO')
        FichaTecnicaItem.objects.create(produto=self.batata, ingrediente=self.batata_ing, quantidade=Decimal('150'))

        self.refri = Produto.objects.create(nome='Coca Lata', categoria='BEBIDA', custo_aquisicao=Decimal('2.50'))

        self.combo = Produto.objects.create(nome='Combo Teste', categoria='COMBO')
        FichaTecnicaItem.objects.create(produto=self.combo, produto_componente=self.lanche, quantidade=Decimal('1'))
        FichaTecnicaItem.objects.create(produto=self.combo, produto_componente=self.batata, quantidade=Decimal('1'))
        FichaTecnicaItem.objects.create(produto=self.combo, produto_componente=self.refri, quantidade=Decimal('1'))

    def test_custo_do_combo_soma_componentes(self):
        # lanche 1,00 + batata (150 * 0,01 = 1,50) + refri revenda 2,50 = 5,00
        self.assertEqual(self.combo.custo_total, Decimal('5.00'))

    def test_revenda_usa_custo_aquisicao(self):
        self.assertEqual(self.refri.custo_total, Decimal('2.50'))

    def test_vender_combo_baixa_estoque_dos_componentes(self):
        p = Pedido.objects.create(canal=self.canal, modo_pagamento='DINHEIRO', status='CONCLUIDO')
        PedidoItem.objects.create(pedido=p, produto=self.combo, quantidade=2, preco_unitario=Decimal('30'))
        p.recalcular_valores_financeiros(save=True)
        p.processar_baixa_estoque()

        self.pao.refresh_from_db()
        self.batata_ing.refresh_from_db()
        self.assertEqual(self.pao.estoque_atual, Decimal('98'))       # 100 - 2 combos * 1 pão
        self.assertEqual(self.batata_ing.estoque_atual, Decimal('4700'))  # 5000 - 2 * 150

    def test_protecao_contra_referencia_circular(self):
        # combo aponta pra si mesmo — não deve estourar recursão
        FichaTecnicaItem.objects.create(produto=self.combo, produto_componente=self.combo, quantidade=Decimal('1'))
        _ = self.combo.custo_total  # não levanta RecursionError
        self.assertTrue(True)


# ----------------------------------------------------------------------
# Fotos: redução para WebP (upload e comando otimizar_fotos)
# ----------------------------------------------------------------------
import io
import os
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from PIL import Image

_MEDIA_TESTE = tempfile.mkdtemp(prefix='lolburger_media_')


def _png(lado=2048, cor=(200, 120, 40, 255)):
    b = io.BytesIO()
    Image.new('RGBA', (lado, lado), cor).save(b, 'PNG')
    return b.getvalue()


@override_settings(MEDIA_ROOT=_MEDIA_TESTE)
class FotoProdutoTests(TestCase):
    def tearDown(self):
        shutil.rmtree(_MEDIA_TESTE, ignore_errors=True)
        os.makedirs(_MEDIA_TESTE, exist_ok=True)

    def test_upload_vira_webp_de_ate_800px(self):
        p = Produto.objects.create(nome='Garen', foto=SimpleUploadedFile('garen.png', _png(), 'image/png'))
        self.assertTrue(p.foto.name.startswith('produtos/garen'))
        self.assertTrue(p.foto.name.endswith('.webp'))
        with Image.open(p.foto.path) as im:
            self.assertEqual(im.format, 'WEBP')
            self.assertLessEqual(max(im.size), 800)

    def test_salvar_de_novo_nao_reconverte(self):
        p = Produto.objects.create(nome='Garen', foto=SimpleUploadedFile('garen.png', _png(), 'image/png'))
        nome = p.foto.name
        p.descricao = 'mudou'
        p.save()
        self.assertEqual(p.foto.name, nome)

    def _produto_com_png_antigo(self, nome_arquivo='produtos/antigo.png'):
        caminho = os.path.join(_MEDIA_TESTE, nome_arquivo)
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, 'wb') as f:
            f.write(_png())
        p = Produto.objects.create(nome='Darius')
        Produto.objects.filter(pk=p.pk).update(foto=nome_arquivo)   # como no banco antigo
        return p, caminho

    def test_comando_sem_sim_nao_grava(self):
        p, caminho = self._produto_com_png_antigo()
        call_command('otimizar_fotos', '--limpar-sobras', stdout=io.StringIO())
        p.refresh_from_db()
        self.assertEqual(p.foto.name, 'produtos/antigo.png')
        self.assertTrue(os.path.exists(caminho))

    def test_comando_converte_e_limpa_sobras(self):
        p, caminho = self._produto_com_png_antigo()
        sobra = os.path.join(_MEDIA_TESTE, 'produtos', 'copia_sem_uso.png')
        with open(sobra, 'wb') as f:
            f.write(_png(10))
        call_command('otimizar_fotos', '--sim', '--limpar-sobras', stdout=io.StringIO())
        p.refresh_from_db()
        self.assertEqual(p.foto.name, 'produtos/antigo.webp')
        self.assertTrue(os.path.exists(p.foto.path))
        self.assertFalse(os.path.exists(caminho))
        self.assertFalse(os.path.exists(sobra))

    def test_comando_reaponta_banco_antigo_quando_webp_ja_existe(self):
        # Outro banco (backup) ainda aponta para .png, mas a pasta já tem o .webp
        p, caminho = self._produto_com_png_antigo()
        os.replace(caminho, caminho[:-4] + '.webp')
        call_command('otimizar_fotos', '--sim', stdout=io.StringIO())
        p.refresh_from_db()
        self.assertEqual(p.foto.name, 'produtos/antigo.webp')
