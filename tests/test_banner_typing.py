from io import BytesIO
import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client


def image_file():
    output=BytesIO();Image.new('RGB',(1800,600),'#345BF4').save(output,'JPEG')
    return SimpleUploadedFile('banner.jpg',output.getvalue(),content_type='image/jpeg')


@pytest.fixture
def participants(settings,client,admin,other):
    settings.TI_PRESENCE_USERS=(admin.username,other.username)
    other.is_staff=True;other.save()
    client.force_login(admin,backend='core.authentication.CorporateBackend')
    second=Client();second.force_login(other,backend='core.authentication.CorporateBackend')
    return client,second,admin,other


def test_banner_saved_normalized_private_and_shared_to_ti(participants):
    first,second,admin,_=participants
    assert first.post('/ti/perfil/',{'banner':image_file(),'preferred_name':'Nome de teste'}).status_code==302
    admin.refresh_from_db()
    with Image.open(BytesIO(bytes(admin.banner))) as banner:
        assert banner.size==(1200,400) and banner.format=='JPEG'
    assert first.get('/ti/perfil/banner/').content==bytes(admin.banner)
    roster=second.post('/ti/presenca/').json()['members']
    assert roster[0]['name']=='Nome de teste' and roster[0]['banner']
    response=second.get(roster[0]['banner'])
    assert response.status_code==200 and response['Cache-Control']=='private, no-store'
    assert first.post('/ti/perfil/',{'remove_banner':'on'}).status_code==302
    assert first.get('/ti/perfil/banner/').status_code==404


def test_banner_cannot_be_uploaded_and_removed_together(participants):
    response=participants[0].post('/ti/perfil/',{'banner':image_file(),'remove_banner':'on'})
    assert response.status_code==200 and response.context['form'].non_field_errors()


def test_regular_user_cannot_see_banner(client,user,participants):
    client.force_login(user,backend='core.authentication.CorporateBackend')
    assert client.get('/ti/perfil/banner/').status_code==403
    assert client.get(f'/ti/equipe/{participants[2].pk}/banner/').status_code==403


def test_profile_crop_dialog_available(participants):
    body=participants[0].get('/ti/perfil/').content.decode()
    assert 'crop-dialog' in body and 'profile-media.js' in body and 'profile-cover' in body


def test_ajax_save_retains_success_message(participants):
    first,_,admin,_=participants
    response=first.post('/ti/perfil/',{'preferred_name':'Preferência local'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
    assert response.json()=={'saved':True}
    assert 'Seu perfil foi atualizado.' in first.get('/ti/perfil/').content.decode()
