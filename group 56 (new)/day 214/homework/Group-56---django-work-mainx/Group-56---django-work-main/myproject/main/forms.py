from django import forms
from .models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ('title', 'desc', 'rating')
        labels = {
            'desc': 'review',
            'rating': 'rating (1-5)',
        }

    def clean_rating(self):
        rating = self.cleaned_data.get('rating')
        if rating is not None and not 1 <= rating <= 5:
            raise forms.ValidationError("rating should be between 1 and 5")
        return rating
