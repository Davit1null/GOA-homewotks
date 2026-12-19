from django.shortcuts import render, redirect
from .utils import get_all_reviews
from .forms import ReviewForm


# Create your views here.
def main(request):
    context = {
        'all_reviews': get_all_reviews()
    }
    return render(request, 'index.html', context)


def about(request):
    return render(request, 'about.html')


def contact(request):
    return render(request, 'contact.html')


def services(request):
    form = ReviewForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        form.save()  # (the old add_review helper crashed with AttributeError: 'QueryDict' has no 'POST')
        return redirect('main_page')

    return render(request, 'services.html', {
        'review_form': form
    })
