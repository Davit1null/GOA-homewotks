from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from .forms import ChatMessageForm
from .models import ChatMessage

HISTORY_SIZE = 50


def _serialize(message):
    return {
        'id': message.id,
        'user': message.user.username,
        'user_id': message.user_id,
        'text': message.text,
        'created_at': message.created_at.isoformat(),
    }


@login_required
def chat_room(request):
    form = ChatMessageForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        message = form.save(commit=False)
        message.user = request.user
        message.save()
        return redirect('chat_room')

    # last HISTORY_SIZE messages, oldest first
    latest = list(ChatMessage.objects.select_related('user').order_by('-id')[:HISTORY_SIZE])[::-1]
    return render(request, 'chat_room.html', {
        'chat_messages': latest,
        'last_id': latest[-1].id if latest else 0,
        'chat_form': form,
    })


# polled by the page every few seconds: GET chat/messages/?after=<last id the page already has>
@login_required
@require_GET
def chat_messages(request):
    try:
        after = int(request.GET.get('after', 0))
    except ValueError:
        after = 0
    new = ChatMessage.objects.select_related('user').filter(id__gt=after).order_by('id')[:200]
    return JsonResponse({'messages': [_serialize(m) for m in new]})
