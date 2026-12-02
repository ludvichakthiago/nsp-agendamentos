from datetime import timedelta
import pytest
from django.utils import timezone
from core.models import Equipment, User

@pytest.fixture
def user(db):
    return User.objects.create_user(username='colaborador.ficticio', first_name='Ana', last_name='Exemplo',
                                    email='ana@example.invalid', department='Engenharia')

@pytest.fixture
def other(db):
    return User.objects.create_user(username='outro.ficticio', first_name='Carlos', email='carlos@example.invalid')

@pytest.fixture
def admin(db):
    return User.objects.create_user(username='ti.ficticia', first_name='Bruno', is_staff=True)

@pytest.fixture
def equipment(db):
    item, _ = Equipment.objects.get_or_create(asset_tag='000004', defaults={'name':'Projetor Exemplo',
        'category':'Projetor', 'pickup_location':'TI fictícia'})
    return item

@pytest.fixture
def dates():
    start = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
    return start, start + timedelta(hours=2)

@pytest.fixture
def reservation(user, equipment, dates):
    from core.services import create_reservation
    return create_reservation(user, equipment.pk, *dates, 'Apresentação fictícia')
