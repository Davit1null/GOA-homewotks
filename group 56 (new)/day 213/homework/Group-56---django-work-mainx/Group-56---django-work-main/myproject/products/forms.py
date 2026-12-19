from django import forms
from .models import Product, Comment

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


class ProductAddForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ('title', 'price', 'desc', 'rating', 'image')

    # Level 207: validations for adding a post
    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if len(title) < 3:
            raise forms.ValidationError("title should be at least 3 characters long")
        return title

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price <= 0:
            raise forms.ValidationError("price should be greater than 0")
        return price

    def clean_rating(self):
        rating = self.cleaned_data.get('rating')
        if rating is not None and not 1 <= rating <= 5:
            raise forms.ValidationError("rating should be between 1 and 5")
        return rating

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'size') and image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError("image is too large (max 5 MB)")
        return image


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)

    def clean_text(self):
        text = (self.cleaned_data.get('text') or '').strip()
        if not text:
            raise forms.ValidationError("comment can't be empty")
        return text
