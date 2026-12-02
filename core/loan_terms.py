"""Preenchimento sobre o PDF do ODT original FOR-DEMO-01 v01.

O documento é gerado uma vez na retirada; reimpressões usam os mesmos bytes.
"""
from io import BytesIO
from pathlib import Path
from django.utils import timezone

ASSETS = Path(__file__).resolve().parent / 'assets'


def full_name(user):
    # Nome civil/corporativo, nunca o apelido editável do perfil.
    return user.get_full_name().strip() or user.username


def term_snapshot(reservation, movement):
    return {
        'template': 'FOR-DEMO-01 v01', 'rendering': 'original-overlay-v1', 'reservation': reservation.number,
        'technician': full_name(movement.actor), 'collaborator': full_name(reservation.user),
        'registration': '', 'department': reservation.department,
        'extension': reservation.contact_extension, 'category': reservation.equipment.category,
        'equipment': reservation.equipment.name, 'asset_tag': reservation.equipment.asset_tag,
        'condition': movement.condition, 'notes': '\n'.join(filter(None, [reservation.notes, movement.notes])),
        'accessories': reservation.accessories_display,
        'mouse': reservation.accessory_mouse,
        'other_accessories': ', '.join(filter(None, [
            'Cabo HDMI' if reservation.accessory_hdmi else '',
            (reservation.accessory_details or 'Outro acessório') if reservation.accessory_other else '',
        ])),
        'pickup': timezone.localtime(reservation.checked_out_at).strftime('%d/%m/%Y às %H:%M'),
        'return': timezone.localtime(reservation.ends_at).strftime('%d/%m/%Y às %H:%M'),
    }


def generate_pdf(data):
    """Preenche os espaços do PDF do ODT original, sem redesenhar o formulário."""
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from django.core.exceptions import ValidationError

    base = PdfReader(str(__import__('os').environ.get('LOAN_TERM_TEMPLATE_PATH') or ASSETS / 'loan-template-example.pdf'))
    page = base.pages[0]
    buffer = BytesIO()
    layer = canvas.Canvas(buffer, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))

    def fill(label, value, x, y, width, *, center=False):
        value = ' '.join(str(value or '').split())
        if not value:
            return
        # Mantém fonte e geometria do padrão; nunca corta silenciosamente dados
        # nem desloca textos, assinaturas ou campos para outra página.
        size = 10.0
        while size > 8 and stringWidth(value, 'Times-Roman', size) > width:
            size = round(size - .25, 2)
        if stringWidth(value, 'Times-Roman', size) > width:
            raise ValidationError(f'O campo {label} excede o espaço do termo padrão. '
                                  'Reduza o texto antes de registrar a retirada; nenhum dado foi cortado.')
        layer.setFont('Times-Roman', size)
        if center:
            layer.drawCentredString(x + width/2, y + 1.5, value)
        else:
            layer.drawString(x + 2, y + 1.5, value)

    fill('responsável da TI', data['technician'], 210.65, 712.29, 322)
    fill('nome do colaborador', data['collaborator'], 96, 646.04, 300)
    # Matrícula preservada em branco.
    fill('setor', data['department'], 85.35, 628.74, 217)
    fill('ramal', data['extension'], 341, 628.74, 63)
    fill('tipo', data['category'], 199.55, 560.74, 333)
    fill('marca/modelo', data['equipment'], 125.9, 541.79, 407)
    fill('patrimônio', data['asset_tag'], 110.95, 522.84, 422)
    fill('OBS', ' '.join(filter(None, [data['condition'], data['notes']])), 85.1, 503.89, 448)
    def mark_option(prefix):
        # Centro dos três espaços entre os parênteses originais, sem o
        # deslocamento usado para preencher texto sobre as linhas do termo.
        center = 56.8 + stringWidth(prefix + '(', 'Times-Roman', 10) + stringWidth('   ', 'Times-Roman', 10)/2
        layer.setFont('Times-Roman', 9)
        layer.drawCentredString(center, 437.7, 'X')

    if data['mouse']:
        mark_option('(   ) Carregador   ')
    if data['other_accessories']:
        mark_option('(   ) Carregador   (   ) Mouse   (   ) Teclado   ')
        fill('outros acessórios', data['other_accessories'], 278.96, 438.19, 253)

    def fill_date(value, x, y):
        # O padrão tem somente data (dd/mm/aaaa), sem campo para hora.
        parts = str(value or '')[:10].split('/')
        if len(parts) != 3:
            raise ValidationError('Data inválida para preencher o termo padrão.')
        day, month, year = parts
        fill('dia', day, x, y, 45, center=True)
        fill('mês', month, x + 50.28, y, 50, center=True)
        fill('ano', year, x + 105.56, y, 55, center=True)

    fill_date(data['pickup'], 135.95, 371.94)
    fill_date(data['return'], 152.6, 354.64)
    layer.save()
    page.merge_page(PdfReader(BytesIO(buffer.getvalue())).pages[0])
    output = BytesIO()
    writer = PdfWriter()
    writer.add_page(page)
    writer.add_metadata({'/Title': 'Termo de empréstimo de equipamento', '/Author': 'Hospital Exemplo'})
    writer.write(output)
    return output.getvalue()
