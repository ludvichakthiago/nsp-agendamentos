from django.db import migrations

def seed(apps, schema_editor):
    Equipment = apps.get_model('core', 'Equipment')
    for name, tag, category in [('Notebook Exemplo A', '1001', 'Notebook'), ('Notebook Exemplo B', '1002', 'Notebook'),
                                 ('Notebook Exemplo C', '1003', 'Notebook'), ('Projetor Exemplo', '000004', 'Projetor')]:
        Equipment.objects.get_or_create(asset_tag=tag, defaults={'name': name, 'category': category,
            'description': '', 'pickup_location': 'Consultar a equipe de TI', 'status': 'active',
            'user_notes': 'Confirme o local de retirada com a TI antes de buscar o equipamento.'})

class Migration(migrations.Migration):
    dependencies = [('core', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
