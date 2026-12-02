import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class User(AbstractUser):
    preferred_name = models.CharField('Nome de exibição', max_length=80, blank=True)
    avatar = models.BinaryField(default=bytes, blank=True, editable=False)
    banner = models.BinaryField(default=bytes, blank=True, null=True, editable=False)
    ad_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    department = models.CharField('Departamento', max_length=160, blank=True)
    directory_dn = models.CharField(max_length=1024, blank=True)
    privilege_checked_at = models.DateTimeField(null=True)

    @property
    def display_name(self):
        return self.preferred_name or self.get_full_name() or self.username

    @property
    def avatar_version(self):
        import hashlib
        return hashlib.sha256(bytes(self.avatar)).hexdigest()[:12] if self.avatar else ''

    @property
    def banner_version(self):
        import hashlib
        return hashlib.sha256(bytes(self.banner)).hexdigest()[:12] if self.banner else ''

class Presence(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='presences')
    session = models.ForeignKey('sessions.Session', on_delete=models.CASCADE)
    tab_id = models.UUIDField(default=uuid.UUID(int=0))
    is_open = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(default=timezone.now, db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['session', 'tab_id'], name='unique_presence_tab')]


# Historico legado do chat desativado. Sem rotas ou gravacoes pela aplicacao.
# Mantido para preservar dados existentes e a cadeia de migracoes.
class TeamChatRoom(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name='one_team_chat_room')]


class TeamChatMessage(models.Model):
    room = models.ForeignKey(TeamChatRoom, on_delete=models.PROTECT, default=1)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    body = models.CharField(max_length=2000)
    client_id = models.UUIDField()
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        ordering = ['pk']
        constraints = [models.UniqueConstraint(fields=['author', 'client_id'], name='unique_chat_submission')]


class TeamChatRead(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    last_read_id = models.PositiveBigIntegerField(default=0)


class TeamChatTyping(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session = models.ForeignKey('sessions.Session', on_delete=models.CASCADE)
    tab_id = models.UUIDField()
    expires_at = models.DateTimeField(db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['session', 'tab_id'], name='unique_chat_typing_tab')]


class Timestamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

class Equipment(Timestamped):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Ativo'
        MAINTENANCE = 'maintenance', 'Em manutenção'
        INACTIVE = 'inactive', 'Inativo'
    name = models.CharField('Nome', max_length=160)
    asset_tag = models.CharField('Patrimônio', max_length=40, unique=True)
    category = models.CharField('Categoria', max_length=80)
    description = models.TextField('Descrição', blank=True)
    pickup_location = models.CharField('Local de retirada', max_length=200)
    status = models.CharField('Status', max_length=20, choices=Status.choices, default=Status.ACTIVE)
    user_notes = models.TextField('Orientações ao usuário', blank=True)
    class Meta:
        ordering = ['name']
    def __str__(self):
        return f'{self.name} · {self.asset_tag}'

class Reservation(Timestamped):
    class Status(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmada'
        IN_USE = 'in_use', 'Em uso'
        COMPLETED = 'completed', 'Concluída'
        CANCELLED = 'cancelled', 'Cancelada'
        NO_SHOW = 'no_show', 'Não retirada'
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT, related_name='reservations')
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='reservations')
    responsible_name = models.CharField(max_length=200)
    department = models.CharField(max_length=160, blank=True)
    purpose = models.TextField('Finalidade', max_length=2000)
    usage_location = models.CharField('Local de utilização', max_length=500, blank=True, default='', db_default='')
    contact_extension = models.CharField('Ramal', max_length=20, blank=True, default='', db_default='')
    starts_at = models.DateTimeField('Retirada prevista')
    ends_at = models.DateTimeField('Devolução prevista')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONFIRMED)
    accessory_hdmi = models.BooleanField('Cabo HDMI', default=False, db_default=False)
    accessory_mouse = models.BooleanField('Mouse', default=False, db_default=False)
    accessory_other = models.BooleanField('Outro acessório', default=False, db_default=False)
    accessory_details = models.CharField('Outro acessório solicitado', max_length=500, blank=True, default='', db_default='')
    notes = models.TextField('Observações', blank=True, max_length=2000)
    checked_out_at = models.DateTimeField(null=True)
    returned_at = models.DateTimeField(null=True)
    last_admin = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name='+')
    change_reason = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    class Meta:
        ordering = ['-starts_at']
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='reservation_positive_period'),
                       models.UniqueConstraint(fields=['equipment'], condition=Q(status='in_use'), name='one_physical_loan')]
    @property
    def accessories_display(self):
        items = []
        if self.accessory_hdmi:
            items.append("Cabo HDMI")
        if self.accessory_mouse:
            items.append("Mouse")
        if self.accessory_other:
            items.append(self.accessory_details or "Outro acessório")
        return ", ".join(items)
    @property
    def overdue(self):
        return self.status == self.Status.IN_USE and self.ends_at < timezone.now()
    @property
    def number(self):
        return f'RES-{self.pk:05d}'

class Occupancy(Timestamped):
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT, related_name='occupancies')
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT, null=True, related_name='occupancy')
    starts_at = models.DateTimeField('Início')
    ends_at = models.DateTimeField('Fim')
    active = models.BooleanField(default=True)
    reason = models.CharField('Motivo do bloqueio', max_length=500, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    class Meta:
        indexes = [models.Index(fields=['equipment', 'active', 'starts_at', 'ends_at'])]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='occupancy_positive_period')]

class Movement(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name='movements')
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, choices=[('checkout', 'Retirada'), ('return', 'Devolução')])
    condition = models.CharField('Condições do equipamento', max_length=500)
    notes = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)


class LoanDocument(models.Model):
    """Cópia imutável do termo gerado na retirada, inclusive quando não impresso."""
    movement = models.OneToOneField(Movement, on_delete=models.PROTECT, related_name='loan_document')
    snapshot = models.JSONField()
    pdf = models.BinaryField(editable=False)
    created_at = models.DateTimeField(auto_now_add=True)


class PrintJob(models.Model):
    class State(models.TextChoices):
        PENDING = 'pending', 'Aguardando envio'
        SUBMITTING = 'submitting', 'Enviando à fila'
        SUBMITTED = 'submitted', 'Aceito pela fila de impressão'
        FAILED = 'failed', 'Falha no envio'
        UNCERTAIN = 'uncertain', 'Envio não confirmado: confira a fila antes de repetir'

    document = models.OneToOneField(LoanDocument, on_delete=models.PROTECT, related_name='print_job')
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    queue = models.CharField(max_length=100)
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)
    spool_id = models.CharField(max_length=120, blank=True)
    error_code = models.CharField(max_length=60, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Audit(models.Model):
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    entity = models.CharField(max_length=30)
    entity_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=40)
    changes = models.JSONField(default=dict)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    @property
    def action_label(self):
        return {'created':'Criação', 'edited':'Alteração', 'updated':'Atualização', 'cancelled':'Cancelamento',
                'checkout':'Retirada', 'return':'Devolução', 'no_show':'Não retirada',
                'maintenance_created':'Bloqueio de manutenção', 'maintenance_released':'Liberação de manutenção',
                'retry_requested':'Reprocessamento solicitado', 'slack_test':'Teste manual do Slack',
                'profile_updated':'Atualização do perfil'}.get(self.action, self.action)
    @property
    def entity_label(self):
        return {'Reservation':'Reserva','Equipment':'Equipamento','Occupancy':'Bloqueio',
                'Notification':'Notificação', 'SlackTest':'Integração Slack', 'User':'Perfil'}.get(self.entity,self.entity)

class Notification(Timestamped):
    class State(models.TextChoices):
        PENDING = 'pending', 'Pendente'
        PROCESSING = 'processing', 'Em processamento'
        SENT = 'sent', 'Enviada'
        FAILED = 'failed', 'Falha'
        CANCELLED = 'cancelled', 'Invalidada'
        SIMULATED = 'simulated', 'Simulada — não enviada'
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name='notifications')
    reservation_version = models.PositiveIntegerField()
    event = models.CharField(max_length=30)
    channel = models.CharField(max_length=10, choices=[('email', 'E-mail'), ('slack', 'Slack')])
    dedupe_key = models.CharField(max_length=160, unique=True)
    due_at = models.DateTimeField()
    state = models.CharField(max_length=20, choices=State.choices, default=State.PENDING)
    attempts = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True)
    claim_token = models.UUIDField(default=uuid.uuid4)
    last_error = models.CharField(max_length=100, blank=True)
    sent_at = models.DateTimeField(null=True)
    class Meta:
        indexes = [models.Index(fields=['state', 'due_at'])]
    @property
    def event_label(self):
        return {'confirmed':'Confirmação', 'changed':'Alteração', 'cancelled':'Cancelamento',
                'reminder':'Lembrete de retirada', 'return_reminder':'Lembrete de devolução'}.get(self.event,self.event)
    @property
    def error_label(self):
        return {'smtp_configuration_missing':'Configuração SMTP incompleta',
            'email_address_missing_or_invalid':'E-mail ausente ou inválido no cadastro corporativo',
            'smtp_tls_required':'Habilite TLS no SMTP', 'smtp_delivery_failed':'Falha no SMTP; verifique conexão e credenciais',
            'slack_configuration_missing':'Configuração Slack incompleta', 'slack_api_rejected':'Slack recusou a mensagem; confira canal e permissões',
            'slack_delivery_failed':'Falha ao conectar ao Slack', 'channel_disabled':'Canal desabilitado na configuração',
            'slack_rate_limited':'Limite temporário do Slack; nova tentativa programada',
            'external_delivery_disabled':'Envio externo desabilitado',
            'attempt_limit_or_interrupted_delivery':'Limite atingido após tentativas ou interrupção'}.get(self.last_error, 'Falha de entrega; consulte a configuração' if self.last_error else '')

class LoginThrottle(models.Model):
    key = models.CharField(max_length=64, unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField(default=timezone.now)
