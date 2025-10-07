from django.urls import path,include
from . import views
from django.contrib.auth import views as auth_views
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from catalog.admin import admin_site 

app_name = 'catalog'

urlpatterns = [
    # Pages principales
    path('admin/', admin_site.urls),
  
    path('', views.home, name='home'),
   
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    
    # Panier
    path('add-to-cart/', views.add_to_cart, name='add_to_cart'),
    path('get-cart/', views.get_cart, name='get_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('delete-order/<int:order_id>/', views.delete_order, name='delete_order'),

    # Compte utilisateur
    path('account/', views.account, name='account'),
    path('account/order/<int:order_id>/', views.order_detail, name='order_detail'),
    path('order/confirmation/<int:order_id>/', views.order_confirmation, name='order_confirmation'),


    # Authentification
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', auth_views.LogoutView.as_view(next_page='catalog:home'), name='logout'),

    path('order/<int:order_id>/activate/', views.activate_order, name='activate_order'),
    path('order/<int:order_id>/manage/', views.manage_order, name='manage_order'),
    path('my-orders/', views.my_orders, name='my_orders'),
    path('delete-all-managed/', views.delete_all_managed_orders, name='delete_all_managed_orders'),
    path('orders/<int:order_id>/cancel/', views.cancel_order, name='cancel_order'),
    path('smart-recommendations/', views.get_smart_recommendations, name='get_smart_recommendations'),
    path("promotions/active/", views.get_active_promotions, name="get_active_promotions"),

]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
