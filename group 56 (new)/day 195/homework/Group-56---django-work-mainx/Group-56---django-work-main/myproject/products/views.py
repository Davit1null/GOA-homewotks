from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import ProductAddForm, CommentForm
from .utils import get_all_products, get_product_info, delete_product as remove_product


# Create your views here.
def all_products(request):
    return render(request, 'products_index.html', {
        'all_products': get_all_products()
    })


@login_required
def add_product(request):
    # request.FILES holds the uploaded image
    form = ProductAddForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        product = form.save(commit=False)
        product.user = request.user
        product.save()
        return redirect('all_products')

    return render(request, 'add_product.html', {
        'product_add_form': form
    })


# Level 204 #7: removing a post - only the owner can do it.
# (the view is named delete_product, the helper from utils is imported as remove_product,
#  otherwise the view would call itself)
@login_required
@require_POST  # deleting must never happen from a plain link / GET request
def delete_product(request, id):
    product = get_product_info(id=id)
    if product.user_id != request.user.id:
        raise PermissionDenied  # 403
    remove_product(id=product.id)
    return redirect('all_products')


def product_details(request, id):
    found_product = get_product_info(id=id)
    context = {
        'product_detail': found_product,
        'product_holder': found_product.user,
        'comments': found_product.comments.select_related('user'),
        'comment_form': CommentForm(),
        'likes_count': found_product.likes.count(),
        'liked': request.user.is_authenticated and found_product.likes.filter(pk=request.user.pk).exists(),
    }
    return render(request, 'product_details.html', context)


# Level 204 #9: like / unlike (toggle)
@login_required
@require_POST
def like_product(request, id):
    product = get_product_info(id=id)
    if product.likes.filter(pk=request.user.pk).exists():
        product.likes.remove(request.user)
    else:
        product.likes.add(request.user)
    return redirect('product_detail', id=product.id)


# Level 204 #10: comment on a post
@login_required
@require_POST
def add_comment(request, id):
    product = get_product_info(id=id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.product = product
        comment.user = request.user
        comment.save()
        return redirect('product_detail', id=product.id)

    return render(request, 'product_details.html', {
        'product_detail': product,
        'product_holder': product.user,
        'comments': product.comments.select_related('user'),
        'comment_form': form,
        'likes_count': product.likes.count(),
        'liked': product.likes.filter(pk=request.user.pk).exists(),
    }, status=400)
