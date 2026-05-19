import logging
import os
import time
from pathlib import Path

from django.conf import settings
from django.contrib.auth import login
from django.db import IntegrityError, transaction

from label_studio.core.utils.params import get_bool_env, get_env

logger = logging.getLogger(__name__)

LOCAL_HOSTS = {'127.0.0.1', 'localhost', '::1'}
LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY = 'local_bootstrap_logged_out'
LOCAL_BOOTSTRAP_EXCLUDED_PATHS = {'/logout', '/admin/logout', '/api-auth/logout'}
DEFAULT_BOOTSTRAP_EMAIL = 'admin@localhost'
DEFAULT_BOOTSTRAP_PASSWORD = 'ChangeMe123!'
DEFAULT_PROJECT_TITLE = '英语学习语音标注'
DEFAULT_PROJECT_DESCRIPTION = '本地自动恢复的中文标注项目，已接入 ASR 预测后端。'
DEFAULT_ML_BACKEND_URL = 'http://ml-backend:9090'
DEFAULT_SAMPLE_AUDIO = '/static/samples/game.wav'
DEFAULT_ML_BACKEND_TITLE = '本地语音模型'
LEGACY_ASR_HYPOTHESES_MARKERS = (
    'name="transcriptions"',
    'value="$transcriptions"',
)


def local_bootstrap_enabled() -> bool:
    return get_bool_env('LOCAL_BOOTSTRAP_ENABLED', True)


def is_local_request(request) -> bool:
    host = request.get_host().split(':', 1)[0].lower()
    return host in LOCAL_HOSTS


def clear_local_bootstrap_logout(request) -> None:
    if hasattr(request, 'session'):
        request.session.pop(LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY, None)


def mark_local_bootstrap_logged_out(request) -> None:
    if hasattr(request, 'session'):
        request.session[LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY] = True


def was_local_bootstrap_logged_out(request) -> bool:
    return bool(getattr(request, 'session', {}).get(LOCAL_BOOTSTRAP_LOGOUT_SESSION_KEY))


def should_auto_bootstrap(request) -> bool:
    if not local_bootstrap_enabled():
        return False
    if getattr(request, 'user', None) and request.user.is_authenticated:
        return False
    if request.path.rstrip('/') in LOCAL_BOOTSTRAP_EXCLUDED_PATHS:
        return False
    if was_local_bootstrap_logged_out(request):
        return False
    return is_local_request(request)


def _bootstrap_email() -> str:
    return get_env('LOCAL_BOOTSTRAP_EMAIL', DEFAULT_BOOTSTRAP_EMAIL)


def _bootstrap_password() -> str:
    return get_env('LOCAL_BOOTSTRAP_PASSWORD', DEFAULT_BOOTSTRAP_PASSWORD)


def _repair_env_text(value: str) -> str:
    if not isinstance(value, str):
        return value
    if not any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
        return value
    try:
        repaired = value.encode('utf-8', 'surrogateescape').decode('utf-8')
    except UnicodeError:
        logger.warning('Failed to repair surrogate-containing bootstrap environment text')
        return value
    logger.warning('Repaired surrogate-containing bootstrap environment text')
    return repaired


def _repair_utf8_misread_as_gbk(value: str) -> str:
    if not isinstance(value, str) or not value:
        return value

    for encoding in ('gbk', 'cp936'):
        try:
            repaired = value.encode(encoding).decode('utf-8')
        except UnicodeError:
            continue
        if repaired != value:
            logger.warning('Repaired bootstrap text mis-decoded through %s', encoding)
            return repaired

    return value


def _get_bootstrap_text_env(name: str, default: str) -> str:
    for env_key in ['LABEL_STUDIO_' + name, 'HEARTEX_' + name, name]:
        value = os.environ.get(env_key)
        if value not in (None, ''):
            return _repair_utf8_misread_as_gbk(_repair_env_text(value))
    return default


def _project_title() -> str:
    return _get_bootstrap_text_env('LOCAL_BOOTSTRAP_PROJECT_TITLE', DEFAULT_PROJECT_TITLE)


def _project_description() -> str:
    return _get_bootstrap_text_env('LOCAL_BOOTSTRAP_PROJECT_DESCRIPTION', DEFAULT_PROJECT_DESCRIPTION)


def _ml_backend_url() -> str:
    return get_env('LOCAL_BOOTSTRAP_ML_URL', DEFAULT_ML_BACKEND_URL)


def _sample_audio_url() -> str:
    return get_env('LOCAL_BOOTSTRAP_SAMPLE_AUDIO', DEFAULT_SAMPLE_AUDIO)


def _ml_backend_title() -> str:
    return get_env('LOCAL_BOOTSTRAP_ML_TITLE', DEFAULT_ML_BACKEND_TITLE)


def _label_config_path() -> Path:
    return (
        Path(settings.BASE_DIR).parent
        / 'annotation_templates'
        / 'audio-speech-processing'
        / 'english-transcription-speaker-segmentation'
        / 'config.xml'
    )


def _load_label_config() -> str:
    return _label_config_path().read_text(encoding='utf-8')


def _is_legacy_asr_hypotheses_config(label_config: str | None) -> bool:
    if not label_config:
        return False
    return all(marker in label_config for marker in LEGACY_ASR_HYPOTHESES_MARKERS)


def _reset_bootstrap_sample_results(project) -> None:
    from tasks.models import Prediction, Task

    Prediction.objects.filter(task__project=project).delete()

    sample_tasks = []
    for task in Task.objects.filter(project=project).order_by('id'):
        data = task.data or {}
        if data.get('source') == 'local-bootstrap' or data.get('title') == '示例音频':
            sample_tasks.append(task.id)

    if not sample_tasks:
        return

    project.tasks.filter(id__in=sample_tasks).update(is_labeled=False, total_annotations=0, cancelled_annotations=0)

    for task in project.tasks.filter(id__in=sample_tasks):
        task.annotations.all().delete()


def ensure_local_bootstrap(request) -> None:
    if not should_auto_bootstrap(request):
        return

    from organizations.models import Organization
    from users.models import User

    email = _bootstrap_email()
    user = User.objects.filter(email=email).first()

    if user is None and not User.objects.exists():
        logger.info('Creating local bootstrap admin user %s', email)
        try:
            user = User.objects.create_user(email=email, password=_bootstrap_password())
        except IntegrityError:
            user = User.objects.filter(email=email).first()
    elif user is None and User.objects.count() == 1:
        user = User.objects.order_by('id').first()

    if user is None:
        return

    _ensure_bootstrap_admin(user)

    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        org = Organization.objects.filter(users=user).order_by('id').first()

        if org is None:
            org = Organization.objects.order_by('id').first()
            if org is None:
                logger.info('Creating local bootstrap organization')
                org = Organization.create_organization(created_by=user, title='语音标注工具')
            else:
                org.add_user(user)

        if user.active_organization_id != org.id:
            user.active_organization = org
            user.save(update_fields=['active_organization'])

        _ensure_default_project(user, org)

    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    clear_local_bootstrap_logout(request)
    request.session['last_login'] = time.time()
    request.session['keep_me_logged_in'] = True
    request.session.set_expiry(settings.MAX_TIME_BETWEEN_ACTIVITY)


def _ensure_bootstrap_admin(user) -> None:
    update_fields = []
    if not user.is_staff:
        user.is_staff = True
        update_fields.append('is_staff')
    if not user.is_superuser:
        user.is_superuser = True
        update_fields.append('is_superuser')
    if update_fields:
        user.save(update_fields=update_fields)


def _ensure_default_project(user, organization) -> None:
    from ml.models import MLBackend
    from projects.models import Project
    from tasks.models import Annotation, Task

    organization = organization.__class__.objects.select_for_update().get(pk=organization.pk)
    project = Project.objects.filter(organization=organization).order_by('id').first()
    expected_title = _project_title()
    expected_description = _project_description()
    if project is None:
        logger.info('Creating local bootstrap Chinese project')
        project = Project.objects.create(
            title=expected_title,
            created_by=user,
            organization=organization,
            description=expected_description,
            label_config=_load_label_config(),
            show_collab_predictions=True,
            evaluate_predictions_automatically=True,
            reveal_preannotations_interactively=True,
        )
        project.save()
    else:
        update_fields = []
        expected_label_config = _load_label_config()
        repaired_title = _repair_utf8_misread_as_gbk(project.title)
        if not project.title or repaired_title == expected_title:
            if project.title != expected_title:
                project.title = expected_title
                update_fields.append('title')
        if not project.description:
            project.description = expected_description
            update_fields.append('description')
        else:
            repaired_description = _repair_utf8_misread_as_gbk(project.description)
            if repaired_description == expected_description and project.description != expected_description:
                project.description = expected_description
                update_fields.append('description')
        if not project.show_collab_predictions:
            project.show_collab_predictions = True
            update_fields.append('show_collab_predictions')
        if not project.evaluate_predictions_automatically:
            project.evaluate_predictions_automatically = True
            update_fields.append('evaluate_predictions_automatically')
        if not project.reveal_preannotations_interactively:
            project.reveal_preannotations_interactively = True
            update_fields.append('reveal_preannotations_interactively')
        should_force_bootstrap_config = _is_legacy_asr_hypotheses_config(project.label_config)
        if should_force_bootstrap_config and project.label_config != expected_label_config:
            project.label_config = expected_label_config
            update_fields.append('label_config')
            _reset_bootstrap_sample_results(project)
        elif (
            not Annotation.objects.filter(task__project=project).exists()
            and project.label_config != expected_label_config
        ):
            project.label_config = expected_label_config
            update_fields.append('label_config')
        if update_fields:
            logger.info('Repairing bootstrap project metadata fields: %s', ', '.join(update_fields))
            project.save(update_fields=update_fields, recalc=False)

    if not Task.objects.filter(project=project).exists():
        Task.objects.create(
            project=project,
            data={
                'audio': _sample_audio_url(),
                'title': '示例音频',
                'source': 'local-bootstrap',
            },
        )

    backend_url = _ml_backend_url()
    backend_title = _ml_backend_title()
    backend = None
    if backend_url:
        backend = MLBackend.objects.filter(project=project, url=backend_url).order_by('id').first()
    if backend is None and backend_url:
        backend = MLBackend.objects.create(
            project=project,
            url=backend_url,
            title=backend_title,
            auto_update=True,
        )
    elif backend is not None and backend.title != backend_title:
        backend.title = backend_title
        backend.save(update_fields=['title'])
    if backend is not None:
        try:
            backend.update_state()
        except Exception:  # noqa: BLE001
            logger.exception('Failed to initialize bootstrap ML backend %s', backend_url)
        project_update_fields = []
        if project.model_version != backend.title:
            project.model_version = backend.title
            project_update_fields.append('model_version')
        if not project.show_collab_predictions:
            project.show_collab_predictions = True
            project_update_fields.append('show_collab_predictions')
        if not project.evaluate_predictions_automatically:
            project.evaluate_predictions_automatically = True
            project_update_fields.append('evaluate_predictions_automatically')
        if not project.reveal_preannotations_interactively:
            project.reveal_preannotations_interactively = True
            project_update_fields.append('reveal_preannotations_interactively')
        if project_update_fields:
            project.save(update_fields=project_update_fields, recalc=False)
