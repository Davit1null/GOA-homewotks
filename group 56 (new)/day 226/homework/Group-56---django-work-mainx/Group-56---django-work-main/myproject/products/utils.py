from django.shortcuts import get_object_or_404
from .models import Product


def delete_product(id):
    user_delete = Product.objects.get(id=id)
    user_delete.delete()


def get_all_products():
    return Product.objects.select_related('user').order_by('-id')


def get_product_info(id):
    # 404 page instead of a crash (500) when the id doesn't exist
    return get_object_or_404(Product.objects.select_related('user'), id=id)
