import hashlib
from datetime import datetime, time, timedelta
from functools import wraps
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction, IntegrityError
from django.db.models import Q, F
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_GET, require_http_methods
from . import services
from .directory import DirectoryUnavailable
from .forms import ReservationForm, EquipmentForm, MaintenanceForm, OperationForm, ReasonForm, FilterForm
from .models import Equipment, Reservation, Occupancy, Audit, Notification, LoginThrottle
from .notifications import retry_notification
from .forms import SlackTestForm, ProfileForm
from .slack_testing import issue_test_token, send_test
from .printing import printing_available


def context(request):
    data = {'asset_version': settings.STATIC_ASSET_VERSION, 'demo_mode': settings.AUTH_MODE == 'demo', 'external_send': settings.ALLOW_EXTERNAL_SEND,
            'sqlite_mode': settings.DATABASE_ENGINE != 'postgresql'}
    if request.user.is_authenticated and request.user.is_active and request.user.is_staff:
        from .presence import roster
        data['ti_roster'] = roster()
    return data

def admin_view(view):
    @wraps(view)
    @login_required
    def wrapped(request, *args, **kwargs):
        services.admin_only(request.user)
        return view(request, *args, **kwargs)
    return wrapped


@admin_view
@require_GET
def reports(request):
    from django.core.paginator import Paginator
    from .forms import ReportFilterForm
    from .reports import reservations_for, summaries, export_csv
    today = timezone.localdate()
    params = request.GET.copy()
    params.setdefault('start', today.replace(day=1).isoformat())
    params.setdefault('end', today.isoformat())
    form = ReportFilterForm(params)
    valid = form.is_valid()
    if params.get('export', '') not in ('', 'csv'):
        form.add_error(None, 'Formato não disponível. Use a exportação CSV.')
        valid = False
    qs = reservations_for(form.cleaned_data) if valid else Reservation.objects.none()
    if valid and params.get('export') == 'csv':
        return export_csv(qs, form.cleaned_data['start'], form.cleaned_data['end'])
    totals, by_equipment = summaries(qs)
    page = Paginator(qs, 25).get_page(params.get('page'))
    params.pop('page', None)
    params.pop('export', None)
    response = render(request, 'reports.html', {'form': form, 'report_valid': valid, 'totals': totals,
        'by_equipment': by_equipment, 'page': page, 'filter_query': params.urlencode()}, status=200 if valid else 400)
    response['Cache-Control'] = 'private, no-store'
    return response

@admin_view
@require_http_methods(['GET', 'POST'])
def profile(request):
    form = ProfileForm(request.POST if request.method == 'POST' else None,
        request.FILES if request.method == 'POST' else None,
        initial={'preferred_name': request.user.preferred_name})
    if request.method == 'POST' and form.is_valid():
        from .profile_preferences import update_preferences
        update_preferences(request.user, form.cleaned_data['preferred_name'],
            avatar=form.cleaned_data['photo'], remove=form.cleaned_data['remove_photo'],
            banner=form.cleaned_data['banner'], remove_banner=form.cleaned_data['remove_banner'])
        messages.success(request, 'Seu perfil foi atualizado.')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'saved': True})
        return redirect('profile')
    return render(request, 'profile.html', {'form': form})


@admin_view
@require_GET
def profile_photo(request):
    if not request.user.avatar:
        raise Http404
    response = HttpResponse(bytes(request.user.avatar), content_type='image/jpeg')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@admin_view
@require_GET
def profile_banner(request):
    if not request.user.banner:
        raise Http404
    response = HttpResponse(bytes(request.user.banner), content_type='image/jpeg')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@admin_view
@require_http_methods(['GET', 'POST'])
def slack_test(request):
    ready = bool(settings.SLACK_ENABLED and settings.ALLOW_EXTERNAL_SEND
                 and settings.SLACK_BOT_TOKEN and settings.SLACK_CHANNEL_ID)
    form = SlackTestForm(request.POST if request.method == 'POST' else None,
                         initial={'token': issue_test_token(request.user)})
    if request.method == 'POST' and form.is_valid():
        try:
            sent = send_test(request.user, form.cleaned_data['message'], form.cleaned_data['token'])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            if sent:
                messages.success(request, 'Mensagem aceita pelo Slack. Confira o recebimento no canal da TI.')
            else:
                messages.error(request, 'O Slack não confirmou o envio. Confira a conexão, o token, a permissão chat:write e a participação do bot no canal. O resultado foi registrado no histórico; não há reenvio automático deste teste.')
            return redirect('slack_test')
    return render(request, 'slack_test.html', {'form': form, 'slack_ready': ready})


@admin_view
@require_GET
def team_photo(request, pk, banner=False):
    from .models import User
    from django.db.models.functions import Lower
    account = get_object_or_404(User.objects.annotate(normalized_login=Lower('username')),
        pk=pk, normalized_login__in=settings.TI_PRESENCE_USERS, is_staff=True, is_active=True)
    image = account.banner if banner else account.avatar
    if not image:
        raise Http404
    response = HttpResponse(bytes(image), content_type='image/jpeg')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@admin_view
@require_POST
def team_presence(request):
    from .presence import heartbeat, roster
    try:
        heartbeat(request)
    except ValidationError as exc:
        return JsonResponse({'error': exc.messages[0]}, status=400)
    response = JsonResponse({'members': roster()})
    response['Cache-Control'] = 'no-store'
    return response


@admin_view
@require_GET
def communications(request):
    return render(request, 'communications.html')


@sensitive_post_parameters('password')
@require_http_methods(['GET', 'POST'])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    error, status = '', 200
    if request.method == 'POST':
        # Endereço do socket; não confiar em X-Forwarded-For fornecido pelo cliente.
        address = request.META.get('REMOTE_ADDR', 'unknown')
        account = request.POST.get('username', '').strip().lower()[:150] or request.POST.get('demo_account', '')[:150]
        now = timezone.now()
        blocked = False
        with transaction.atomic():
            # Contadores independentes por conta e por origem. Atrás do proxy,
            # o limite de origem é compartilhado; não confiar em cabeçalhos arbitrários.
            for scope, value, limit in [('origin', address, 200), ('account', account, 10)]:
                key = hashlib.sha256(f'{settings.SECRET_KEY}:{scope}:{value}'.encode()).hexdigest()
                throttle, _ = LoginThrottle.objects.select_for_update().get_or_create(key=key)
                if throttle.window_started_at < now - timedelta(minutes=15):
                    throttle.failures = 0
                    throttle.window_started_at = now
                blocked = blocked or throttle.failures >= limit
                throttle.failures += 1
                throttle.save()
        if blocked:
            error, status = 'Muitas tentativas de entrada. Aguarde 15 minutos e tente novamente.', 429
        else:
            try:
                user = authenticate(request, username=request.POST.get('username', '').strip(),
                    password=request.POST.get('password', ''), demo_account=request.POST.get('demo_account'))
                if user:
                    login(request, user)
                    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
                    return redirect('dashboard')
                error, status = 'Login ou senha inválidos. Confira suas credenciais corporativas.', 401
            except DirectoryUnavailable:
                error, status = 'O diretório corporativo está indisponível. Aguarde alguns minutos ou contate a TI.', 503
    return render(request, 'login.html', {'error': error}, status=status)

@require_POST
def sign_out(request):
    logout(request)
    return redirect('login')

@login_required
def dashboard(request):
    from .equipment_status import with_live_status
    now = timezone.now()
    today = timezone.localdate()
    own = Reservation.objects.filter(user=request.user).select_related('equipment')
    data = {'upcoming': own.filter(status='confirmed', ends_at__gte=now).order_by('starts_at')[:6],
            'in_use': own.filter(status='in_use'), 'equipment': with_live_status(Equipment.objects.exclude(status='inactive'), now),
            'today': today, 'own_count': own.filter(status='confirmed', ends_at__gte=now).count()}
    if request.user.is_staff:
        all_reservations = Reservation.objects.select_related('equipment', 'user')
        physical_occupied = Reservation.objects.filter(status='in_use').values('equipment_id')
        maintenance_now = Occupancy.objects.filter(active=True, reservation__isnull=True, starts_at__lte=now, ends_at__gt=now).values('equipment_id')
        data['metrics'] = [('Reservas de hoje', all_reservations.filter(starts_at__date=today).exclude(status='cancelled').count()),
            ('Equipamentos em uso', all_reservations.filter(status='in_use').count()),
            ('Disponíveis fisicamente agora', Equipment.objects.filter(status='active').exclude(pk__in=physical_occupied).exclude(pk__in=maintenance_now).count()),
            ('Retiradas previstas hoje', all_reservations.filter(status='confirmed', starts_at__date=today).count()),
            ('Devoluções previstas hoje', all_reservations.filter(status='in_use', ends_at__date=today).count()),
            ('Equipamentos em manutenção', Equipment.objects.filter(Q(status='maintenance') | Q(pk__in=maintenance_now)).distinct().count()),
            ('Empréstimos em atraso', all_reservations.filter(status='in_use', ends_at__lt=now).count()),
            ('Notificações com falha', Notification.objects.filter(state='failed').count())]
        data['pickups'] = all_reservations.filter(status='confirmed', ends_at__gte=now).order_by('starts_at')[:5]
        data['returns'] = all_reservations.filter(status='in_use').order_by('ends_at')[:5]
    return render(request, 'dashboard.html', data)

@login_required
def reservations(request):
    form = FilterForm(request.GET)
    qs = Reservation.objects.select_related('equipment', 'user')
    if not request.user.is_staff:
        qs = qs.filter(user=request.user)
        form.fields.pop('user')
        form.fields.pop('department')
    if form.is_valid():
        data = form.cleaned_data
        if data['equipment']:
            qs = qs.filter(equipment=data['equipment'])
        if data['status']:
            qs = qs.filter(status=data['status'])
        if data['start']:
            qs = qs.filter(ends_at__date__gte=data['start'])
        if data['end']:
            qs = qs.filter(starts_at__date__lte=data['end'])
        if data['q']:
            query = data['q']
            match = Q(equipment__name__icontains=query) | Q(equipment__asset_tag__icontains=query) | Q(responsible_name__icontains=query)
            number = query.upper().removeprefix('RES-')
            if number.isdigit() and len(number) < 15:
                match |= Q(pk=int(number))
            qs = qs.filter(match)
        if request.user.is_staff:
            if data.get('user'):
                qs = qs.filter(Q(responsible_name__icontains=data['user']) | Q(user__username__icontains=data['user']))
            if data.get('department'):
                qs = qs.filter(department__icontains=data['department'])
    from django.core.paginator import Paginator
    page = Paginator(qs, 25).get_page(request.GET.get('page'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'reservations.html', {'form': form, 'page': page, 'filter_query': query.urlencode()})

@login_required
def reservation_detail(request, pk):
    reservation = get_object_or_404(Reservation.objects.select_related('equipment', 'user'), pk=pk)
    services.own_or_admin(request.user, reservation)
    from .models import LoanDocument
    term = LoanDocument.objects.filter(movement__reservation=reservation).select_related('print_job').first() if request.user.is_staff else None
    return render(request, 'detail.html', {'reservation': reservation, 'loan_term': term,
        'movements': reservation.movements.select_related('actor').order_by('created_at'),
        'audits': Audit.objects.filter(entity='Reservation', entity_id=pk).select_related('actor'),
        'can_edit': (reservation.status == 'confirmed' and (request.user.is_staff or reservation.starts_at > timezone.now() + timedelta(minutes=settings.EDIT_CUTOFF_MINUTES))) or (request.user.is_staff and reservation.status == 'in_use'),
        'can_cancel': reservation.status == 'confirmed' and (request.user.is_staff or reservation.starts_at > timezone.now() + timedelta(minutes=settings.EDIT_CUTOFF_MINUTES))})

@login_required
@require_http_methods(['GET', 'POST'])
def reservation_form(request, pk=None):
    reservation, initial = None, {}
    if pk:
        reservation = get_object_or_404(Reservation, pk=pk)
        services.own_or_admin(request.user, reservation)
        initial = {'equipment': reservation.equipment_id, 'starts_at': reservation.starts_at, 'ends_at': reservation.ends_at,
                   'purpose': reservation.purpose, 'usage_location': reservation.usage_location, 'contact_extension': reservation.contact_extension,
                   'notes': reservation.notes, 'version': reservation.version,
                   **{key: getattr(reservation, key) for key in ('accessory_hdmi', 'accessory_mouse', 'accessory_other', 'accessory_details')}}
    else:
        initial = {key: request.GET.get(key) for key in ('equipment', 'starts_at', 'ends_at') if request.GET.get(key)}
        if request.GET.get('date') and not initial.get('starts_at'):
            try:
                chosen = parse_date(request.GET['date'])
            except ValueError:
                chosen = None
            if chosen:
                minimum = timezone.localtime(services.earliest_pickup())
                suggested = timezone.make_aware(datetime.combine(chosen, time(9)))
                if chosen == minimum.date():
                    suggested = max(suggested, minimum)
                initial['starts_at'] = suggested
                initial['ends_at'] = suggested + timedelta(hours=1)
    form = ReservationForm(request.POST or None, initial=initial, actor=request.user, editing=bool(pk),
        allow_past=bool(reservation and reservation.status == 'in_use' and request.user.is_staff))
    preview = False
    if request.method == 'POST' and form.is_valid() and request.POST.get('back') != 'yes':
        data = form.cleaned_data
        try:
            services.period(data['starts_at'], data['ends_at'], allow_past=bool(reservation and reservation.status == 'in_use' and request.user.is_staff))
            if request.POST.get('confirm') == 'yes':
                if reservation:
                    result = services.edit_reservation(request.user, pk, data['version'], data['starts_at'], data['ends_at'],
                        data['purpose'], data['notes'], data.get('reason', ''), usage_location=data['usage_location'], contact_extension=data['contact_extension'],
                        **{key: data[key] for key in ('accessory_hdmi', 'accessory_mouse', 'accessory_other', 'accessory_details')})
                else:
                    result = services.create_reservation(request.user, data['equipment'].pk, data['starts_at'], data['ends_at'],
                        data['purpose'], data['notes'], data['user'].pk if data.get('user') else None,
                        data.get('reason', ''), usage_location=data['usage_location'], contact_extension=data['contact_extension'],
                        **{key: data[key] for key in ('accessory_hdmi', 'accessory_mouse', 'accessory_other', 'accessory_details')})
                messages.success(request, 'Reserva alterada.' if pk else 'Reserva confirmada. Confira os horários e o local de retirada.')
                return redirect('reservation_detail', pk=result.pk)
            services.free(data['equipment'], data['starts_at'], data['ends_at'], excluding=pk)
            preview = True
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'reservation_form.html', {'form': form, 'editing': bool(pk), 'preview': preview, 'data': form.cleaned_data if preview else None})

@login_required
@require_http_methods(['GET', 'POST'])
def operation(request, pk, action):
    labels = {'cancel': 'Cancelar reserva', 'checkout': 'Registrar retirada', 'return': 'Registrar devolução', 'no_show': 'Registrar não retirada'}
    if action not in labels:
        from django.http import Http404
        raise Http404()
    reservation = get_object_or_404(Reservation.objects.select_related('equipment'), pk=pk)
    services.own_or_admin(request.user, reservation)
    if action != 'cancel':
        services.admin_only(request.user)
    form = OperationForm(request.POST or None, initial={'version': reservation.version})
    if action in ('cancel', 'no_show'):
        form.fields.pop('condition')
        form.fields.pop('notes')
        form.fields['reason'].required = True
    else:
        form.fields['condition'].required = True
    if action != 'checkout':
        form.fields.pop('print_term')
    early_checkout = action == 'checkout' and timezone.now() < reservation.starts_at
    if early_checkout:
        form.fields['reason'].required = True
        form.fields['reason'].label = 'Justificativa da retirada antecipada'
        form.fields['reason'].help_text = ('Ao confirmar, a retirada prevista será ajustada para o horário '
            'da operação, mantendo a devolução prevista e verificando conflitos na agenda.')
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            if action == 'cancel':
                services.cancel_reservation(request.user, pk, data['version'], data['reason'])
            else:
                services.transition(request.user, pk, data['version'], action, data.get('condition', ''), data.get('notes', ''), data['reason'],
                    print_term=action == 'checkout' and data.get('print_term') == 'yes')
            if action == 'checkout':
                messages.info(request, 'Termo enviado para processamento na fila de impressão.' if data.get('print_term') == 'yes' else 'Termo disponível em PDF nos detalhes da reserva.')
            messages.success(request, 'Operação registrada com sucesso.')
            return redirect('reservation_detail', pk=pk)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'operation.html', {'form': form, 'title': labels[action], 'reservation': reservation,
        'early_checkout': early_checkout, 'checkout': action == 'checkout',
        'print_enabled': printing_available()})


@admin_view
@require_GET
def loan_term_pdf(request, pk):
    from .models import LoanDocument
    term = get_object_or_404(LoanDocument, movement__reservation_id=pk)
    response = HttpResponse(bytes(term.pdf), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="termo-RES-{pk:05d}.pdf"'
    response['Cache-Control'] = 'private, no-store'
    return response


@admin_view
@require_http_methods(['GET', 'POST'])
def loan_term_print(request, pk):
    from .models import LoanDocument
    from .printing import request_print
    term = get_object_or_404(LoanDocument, movement__reservation_id=pk)
    form = ReasonForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            request_print(request.user, term.pk, form.cleaned_data['reason'])
            messages.success(request, 'Termo enviado para processamento na fila de impressão.')
            return redirect('reservation_detail', pk=pk)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'loan_term_print.html', {'form': form, 'term': term, 'reservation_id': pk})

@login_required
def calendar(request):
    return render(request, 'calendar.html', {'equipment': Equipment.objects.all(),
        'minimum_pickup': timezone.localtime(services.earliest_pickup())})

def boundary(value):
    try:
        date = parse_date(value)
        if date:
            return timezone.make_aware(datetime.combine(date, time.min))
        dt = parse_datetime(value)
        if dt and timezone.is_aware(dt):
            return dt
    except (ValueError, TypeError):
        pass
    raise ValidationError('Informe um período válido.')

@login_required
@require_GET
def availability(request):
    try:
        start, end = boundary(request.GET.get('start')), boundary(request.GET.get('end'))
        if end <= start or end - start > timedelta(days=62):
            raise ValidationError('Consulte períodos de até 62 dias.')
        qs = Occupancy.objects.filter(active=True, starts_at__lt=end, ends_at__gt=start).exclude(
            reservation__status__in=['cancelled', 'no_show']).select_related('equipment', 'reservation')
        equipment_id = request.GET.get('equipment')
        if equipment_id:
            if not equipment_id.isdigit() or len(equipment_id) > 15:
                raise ValidationError('Escolha um equipamento válido.')
            qs = qs.filter(equipment_id=equipment_id)
        events = []
        for item in qs:
            reservation = item.reservation
            event_start = item.starts_at
            event_end = item.ends_at
            kind = 'reservation' if reservation else 'maintenance'
            if reservation and reservation.status == 'completed' and reservation.returned_at:
                if settings.PREPARATION_MINUTES == 0:
                    continue
                event_end = min(item.ends_at, reservation.returned_at + timedelta(minutes=settings.PREPARATION_MINUTES))
                event_start = max(item.starts_at, reservation.returned_at)
                if event_end <= start or event_start >= end or event_end <= event_start:
                    continue
                kind = 'maintenance'
            can_see = reservation and (request.user.is_staff or reservation.user_id == request.user.pk)
            title = f'{reservation.number} · {reservation.get_status_display()}' if can_see else ('Reservado' if reservation else 'Manutenção')
            if reservation and reservation.status == 'completed':
                title = 'Preparação' if reservation.returned_at else 'Conferência pendente'
            elif reservation and reservation.status == 'confirmed' and item.ends_at <= timezone.now():
                title = 'Período encerrado'
                kind = 'past'
            if request.user.is_staff and reservation:
                title += f' · {reservation.responsible_name}'
            events.append({'id': item.pk, 'equipment': item.equipment_id, 'equipment_name': item.equipment.name,
                'title': title, 'kind': kind,
                'start': timezone.localtime(event_start).isoformat(), 'end': timezone.localtime(event_end).isoformat(),
                'url': f'/reservas/{reservation.pk}/' if can_see else None})
        loans = Reservation.objects.filter(status='in_use').select_related('equipment')
        if equipment_id:
            loans = loans.filter(equipment_id=equipment_id)
        return JsonResponse({'events': events, 'physical_loans': [{'equipment': r.equipment.name, 'overdue': r.overdue} for r in loans]})
    except ValidationError as exc:
        return JsonResponse({'error': ' '.join(exc.messages)}, status=400)

@admin_view
def equipment_list(request):
    return render(request, 'equipment_list.html', {'equipment': Equipment.objects.all()})

@admin_view
@require_http_methods(['GET', 'POST'])
def equipment_form(request, pk=None):
    item = get_object_or_404(Equipment, pk=pk) if pk else None
    form = EquipmentForm(request.POST or None, instance=item, initial={'revision': item.updated_at.isoformat() if item else ''})
    if request.method == 'POST' and form.is_valid():
        try:
            services.save_equipment(request.user, form.cleaned_data, pk, form.cleaned_data['reason'], form.cleaned_data['revision'])
            messages.success(request, 'Equipamento salvo. O histórico foi preservado.')
            return redirect('equipment_list')
        except (ValidationError, IntegrityError) as exc:
            form.add_error(None, exc if isinstance(exc, ValidationError) else 'Este patrimônio já está cadastrado. Confira o número.')
    return render(request, 'simple_form.html', {'form': form, 'title': 'Editar equipamento' if pk else 'Cadastrar equipamento', 'button': 'Salvar equipamento', 'confirm_equipment': True})

@admin_view
@require_http_methods(['GET', 'POST'])
def maintenance(request):
    form = MaintenanceForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            services.create_maintenance(request.user, data['equipment'].pk, data['starts_at'], data['ends_at'], data['reason'])
            messages.success(request, 'Bloqueio de manutenção registrado.')
            return redirect('maintenance')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'maintenance.html', {'form': form, 'blocks': Occupancy.objects.filter(reservation__isnull=True, active=True).select_related('equipment').order_by('starts_at')})

@admin_view
@require_http_methods(['GET', 'POST'])
def maintenance_release(request, pk):
    get_object_or_404(Occupancy, pk=pk, reservation__isnull=True)
    form = ReasonForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            services.release_maintenance(request.user, pk, form.cleaned_data['reason'])
            messages.success(request, 'Bloqueio liberado.')
            return redirect('maintenance')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'simple_form.html', {'form': form, 'title': 'Liberar bloqueio de manutenção', 'button': 'Confirmar liberação'})

@admin_view
def notification_list(request):
    return render(request, 'notifications.html', {'notifications': Notification.objects.select_related('reservation', 'reservation__equipment').order_by('-created_at')[:100]})

@admin_view
@require_http_methods(['GET', 'POST'])
def notification_retry(request, pk):
    get_object_or_404(Notification, pk=pk)
    form = ReasonForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            retry_notification(request.user, pk, form.cleaned_data['reason'])
            messages.success(request, 'Reprocessamento solicitado. O worker tentará novamente.')
            return redirect('notifications')
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, 'simple_form.html', {'form': form, 'title': 'Reprocessar notificação', 'button': 'Solicitar nova tentativa'})

@admin_view
def audit_list(request):
    from django.core.paginator import Paginator
    page = Paginator(Audit.objects.select_related('actor'), 30).get_page(request.GET.get('page'))
    return render(request, 'audit.html', {'page': page})
