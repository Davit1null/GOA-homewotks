from .models import Review


def get_all_reviews():
    return Review.objects.all().order_by('-id')
