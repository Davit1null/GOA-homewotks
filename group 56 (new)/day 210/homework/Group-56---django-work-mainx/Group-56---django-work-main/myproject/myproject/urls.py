"""
URL configuration for myproject project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('user/', include('users.urls')),
    path('product/', include('products.urls')),
    path('chat/', include('chat.urls')),
    path('api/', include('myproject.api_urls')),  # JSON API for the React front end (Levels 213+)
    path('', include('main.urls')),
]

# serve uploaded files (profile pictures, product images) while developing
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
