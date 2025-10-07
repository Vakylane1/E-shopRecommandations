from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from catalog.admin import admin_site 

urlpatterns = [
     path('admin/', admin_site.urls),
    path('', include('catalog.urls')),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),

]
