from django import forms
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import Equipment, Reservation, User
from .services import earliest_pickup

class LocalDateTime(forms.DateTimeField):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, input_formats=['%Y-%m-%dT%H:%M'],
                         widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}), **kwargs)


class ReservationDateTimeWidget(forms.SplitDateTimeWidget):
    template_name = 'widgets/reservation_datetime.html'

    def __init__(self, *, date_label, time_label):
        self.date_label, self.time_label = date_label, time_label
        super().__init__(date_format='%Y-%m-%d', time_format='%H:%M',
                         date_attrs={'type': 'date'}, time_attrs={'type': 'time', 'step': 60})

    def decompress(self, value):
        if isinstance(value, str):
            try:
                value = parse_datetime(value)
            except ValueError:
                value = None
        return super().decompress(value)

    def value_from_datadict(self, data, files, name):
        # Formularios abertos antes da atualizacao ainda podem enviar o campo unico.
        if name in data and not any(f'{name}_{i}' in data for i in range(2)):
            return self.decompress(data[name])
        return super().value_from_datadict(data, files, name)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context['widget']['date_label'] = self.date_label
        context['widget']['time_label'] = self.time_label
        return context


class ReservationDateTime(forms.SplitDateTimeField):
    def hidden_widget(self, attrs=None):
        return forms.SplitHiddenDateTimeWidget(attrs=attrs, date_format='%Y-%m-%d', time_format='%H:%M')

    def __init__(self, *, label, date_label, time_label):
        super().__init__(label=label, input_date_formats=['%Y-%m-%d'], input_time_formats=['%H:%M'],
                         widget=ReservationDateTimeWidget(date_label=date_label, time_label=time_label))

class ReservationForm(forms.Form):
    equipment = forms.ModelChoiceField(label='Equipamento', queryset=Equipment.objects.filter(status='active'))
    starts_at = ReservationDateTime(label='Data e Hora da Retirada', date_label='Data da retirada', time_label='Horário da retirada')
    ends_at = ReservationDateTime(label='Data e Hora da Devolução', date_label='Data da devolução', time_label='Horário da devolução')
    purpose = forms.CharField(label='Finalidade da utilização', max_length=2000, widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Para que você vai utilizar o equipamento?'}))
    usage_location = forms.CharField(label='Local de utilização', max_length=500,
        widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Ex.: setor, sala ou unidade onde será utilizado'}))
    accessory_hdmi = forms.BooleanField(label='Cabo HDMI', required=False)
    contact_extension = forms.CharField(label='Ramal', max_length=20, required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Ex.: 1234', 'autocomplete': 'tel-extension'}))
    accessory_mouse = forms.BooleanField(label='Mouse', required=False)
    accessory_other = forms.BooleanField(label='Outro', required=False, widget=forms.CheckboxInput(attrs={'data-accessory-other': ''}))
    accessory_details = forms.CharField(label='Qual acessório?', required=False, max_length=500,
        widget=forms.TextInput(attrs={'placeholder': 'Descreva o que precisa (opcional)'}))
    notes = forms.CharField(label='Observações (opcional)', required=False, max_length=2000, widget=forms.Textarea(attrs={'rows': 2}))
    user = forms.ModelChoiceField(label='Reservar em nome de', queryset=User.objects.filter(is_active=True), required=False)
    reason = forms.CharField(label='Justificativa administrativa', required=False, max_length=2000, widget=forms.Textarea(attrs={'rows': 2}))
    version = forms.IntegerField(widget=forms.HiddenInput, required=False)

    def __init__(self, *args, actor, editing=False, allow_past=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not allow_past:
            minimum = timezone.localtime(earliest_pickup())
            self.fields['starts_at'].widget.widgets[0].attrs['min'] = minimum.strftime('%Y-%m-%d')
        if not actor.is_staff:
            self.fields.pop('user')
            self.fields.pop('reason')
        if editing:
            self.fields['equipment'].disabled = True
            self.fields['version'].required = True
            self.fields.pop('user', None)

    def clean(self):
        data = super().clean()
        if not data.get('accessory_other'):
            data['accessory_details'] = ''
        data['accessories_display'] = Reservation(**{k: data.get(k, False if k != 'accessory_details' else '') for k in ('accessory_hdmi', 'accessory_mouse', 'accessory_other', 'accessory_details')}).accessories_display
        return data

class EquipmentForm(forms.ModelForm):
    reason = forms.CharField(label='Justificativa do cadastro ou alteração', max_length=2000, widget=forms.Textarea(attrs={'rows': 2}))
    revision = forms.CharField(widget=forms.HiddenInput, required=False)
    confirm = forms.BooleanField(label='Conferi os dados e confirmo o cadastro ou alteração.')
    class Meta:
        model = Equipment
        fields = ['name', 'asset_tag', 'category', 'description', 'pickup_location', 'status', 'user_notes']
        widgets = {'description': forms.Textarea(attrs={'rows': 3}), 'user_notes': forms.Textarea(attrs={'rows': 3})}

class MaintenanceForm(forms.Form):
    equipment = forms.ModelChoiceField(label='Equipamento', queryset=Equipment.objects.all())
    starts_at = LocalDateTime(label='Início do bloqueio')
    ends_at = LocalDateTime(label='Fim do bloqueio')
    reason = forms.CharField(label='Motivo', max_length=500, widget=forms.Textarea(attrs={'rows': 3}))
    confirm = forms.BooleanField(label='Confirmo o bloqueio deste equipamento no período informado.')

class OperationForm(forms.Form):
    print_term = forms.ChoiceField(label='Imprimir o termo de empréstimo?', required=False,
        choices=[('', 'Não imprimir agora'), ('no', 'Não imprimir agora'), ('yes', 'Sim, enviar à impressora')],
        widget=forms.Select)
    version = forms.IntegerField(widget=forms.HiddenInput)
    condition = forms.CharField(label='Condições do equipamento', max_length=500, required=False)
    notes = forms.CharField(label='Observações da operação', required=False, max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))
    reason = forms.CharField(label='Motivo / justificativa', required=False, max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))
    confirm = forms.BooleanField(label='Conferi os dados e confirmo esta operação.')

class ProfileForm(forms.Form):
    preferred_name = forms.CharField(label='Nome de exibição', max_length=80, required=False,
        help_text='Como seu nome aparece na aplicação. Deixe vazio para usar o nome do AD.')
    photo = forms.FileField(label='Foto de perfil', required=False,
        widget=forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        help_text='JPEG, PNG ou WebP. Selecione uma imagem de até 20 MB e ajuste o recorte antes de salvar.')
    remove_photo = forms.BooleanField(label='Remover minha foto atual', required=False)
    banner = forms.FileField(label='Banner do perfil', required=False,
        widget=forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        help_text='Selecione até 20 MB. O recorte horizontal será reduzido antes do envio.')
    remove_banner = forms.BooleanField(label='Remover meu banner atual', required=False)

    def clean_banner(self):
        banner = self.cleaned_data.get('banner')
        if banner:
            from .profile_preferences import normalize_avatar
            return normalize_avatar(banner, banner=True)
        return None

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo:
            from .profile_preferences import normalize_avatar
            return normalize_avatar(photo)
        return None

    def clean(self):
        data = super().clean()
        if data.get('photo') and data.get('remove_photo'):
            raise forms.ValidationError('Escolha uma nova foto ou marque a remoção, uma opção por vez.')
        if data.get('banner') and data.get('remove_banner'):
            raise forms.ValidationError('Escolha um novo banner ou marque a remoção, uma opção por vez.')
        return data


class SlackTestForm(forms.Form):
    message = forms.CharField(label='Mensagem de teste', max_length=1500,
        widget=forms.Textarea(attrs={'rows': 5, 'placeholder': 'Escreva a mensagem que deseja enviar ao canal da TI.'}))
    token = forms.CharField(widget=forms.HiddenInput)
    confirm = forms.BooleanField(label='Confirmo o envio de uma mensagem real ao canal da TI configurado.')


class ReasonForm(forms.Form):
    reason = forms.CharField(label='Justificativa', max_length=2000, widget=forms.Textarea(attrs={'rows': 2}))
    confirm = forms.BooleanField(label='Confirmo esta operação.')

class FilterForm(forms.Form):
    q = forms.CharField(label='Pesquisar', required=False, max_length=100, widget=forms.TextInput(attrs={'placeholder': 'Nome, patrimônio ou RES-00001'}))
    equipment = forms.ModelChoiceField(label='Equipamento', queryset=Equipment.objects.all(), required=False)
    status = forms.ChoiceField(label='Status', choices=[('', 'Todos os status')] + list(Reservation.Status.choices), required=False)
    start = forms.DateField(label='A partir de', required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    end = forms.DateField(label='Até', required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    user = forms.CharField(label='Usuário', required=False, max_length=150)
    department = forms.CharField(label='Departamento', required=False, max_length=160)


class ReportFilterForm(forms.Form):
    start = forms.DateField(label='Retiradas a partir de', input_formats=['%Y-%m-%d'],
                           widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    end = forms.DateField(label='Retiradas até', input_formats=['%Y-%m-%d'],
                         widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    equipment = forms.ModelChoiceField(label='Equipamento', queryset=Equipment.objects.all(), required=False,
                                      empty_label='Todos os equipamentos')
    status = forms.ChoiceField(label='Status', choices=[('', 'Todos os status')] + list(Reservation.Status.choices), required=False)
    user = forms.CharField(label='Responsável', required=False, max_length=150)
    department = forms.CharField(label='Departamento', required=False, max_length=160)
    q = forms.CharField(label='Pesquisar', required=False, max_length=100,
                       widget=forms.TextInput(attrs={'placeholder': 'Equipamento, patrimônio ou número da reserva'}))

    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('end') and data['end'] < data['start']:
            self.add_error('end', 'Escolha uma data igual ou posterior ao início do período.')
        if data.get('end') and data['end'].year >= 9999:
            self.add_error('end', 'Escolha uma data anterior ao ano 9999.')
        return data
