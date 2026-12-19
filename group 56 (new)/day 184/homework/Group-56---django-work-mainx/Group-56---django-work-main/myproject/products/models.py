from django.db import models
from users.models import User


# Create your models here.
class Product(models.Model):
    title = models.CharField()
    price = models.FloatField()
    desc = models.CharField()
    rating = models.IntegerField()
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    # Level 204 #12: post image upload (stored in MEDIA_ROOT/products/)
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    # Level 204 #9: liking a post - one row per (product, user) pair, so nobody can like twice
    likes = models.ManyToManyField(User, related_name='liked_products', blank=True)

    def __str__(self):
        return self.title


# Level 204 #10: commenting on a post
class Comment(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.user.username}: {self.text[:30]}'
