from django.db import migrations

def install(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
        schema_editor.execute('''ALTER TABLE core_occupancy ADD CONSTRAINT no_equipment_overlap
            EXCLUDE USING gist (equipment_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
            WHERE (active)''')

def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute('ALTER TABLE core_occupancy DROP CONSTRAINT IF EXISTS no_equipment_overlap')

class Migration(migrations.Migration):
    dependencies = [('core', '0002_initial_equipment')]
    operations = [migrations.RunPython(install, uninstall)]
