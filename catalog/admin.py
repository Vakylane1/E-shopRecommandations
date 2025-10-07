from django.contrib import admin
from .models import Family, Product, Recommendation, Order, Promotion, User
from django.template.response import TemplateResponse
from django.urls import path
from django.db.models import Sum, Count
from django.utils.timezone import now
from django.db.models.functions import TruncMonth
from django.utils.timezone import now, timedelta
from django.db.models.functions import TruncDay
from django.contrib.auth.models import User


@admin.register(Family)
class FamilyAdmin(admin.ModelAdmin):
    list_display = ('name',)

    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" width="50" height="50" />'
        return "Aucune image"
    image_preview.allow_tags = True
    image_preview.short_description = "Aperçu"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name','family','price','recommendable')
    list_filter = ('family','recommendable')
    search_fields = ('name',)
    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" width="50" height="50" />'
        return "Aucune image"
    image_preview.allow_tags = True
    image_preview.short_description = "Aperçu"

@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ('id','get_source','active')
    list_filter = ('active',)
    filter_horizontal = ('recommended_products',)
    def get_source(self, obj):
        return obj.source_product or obj.source_family
    get_source.short_description = 'Source'

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'created_at', 'total_price', 'status')
    list_filter = ('status', 'created_at')
    search_fields = ('user__username',)
    list_editable = ('status',) 


    def activate_order(self, request, queryset):
        # active uniquement les commandes en attente
        updated = queryset.filter(status='pending').update(status='active')
        self.message_user(request, f"{updated} commande(s) activée(s).")
    activate_order.short_description = "Activer les commandes sélectionnées"

    def manage_order(self, request, queryset):
        # gère uniquement les commandes actives
        updated = queryset.filter(status='active').update(status='managed')
        self.message_user(request, f"{updated} commande(s) gérée(s).")
    manage_order.short_description = "Gérer les commandes sélectionnées"

from .models import Promotion  # si tu as ce modèle

@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = ('title', 'product', 'discount_percentage', 'active', 'start_date', 'end_date')
    list_filter = ('active', 'start_date', 'end_date')
    search_fields = ('title', 'product__name')


# catalog/admin.py

class MyAdminSite(admin.AdminSite):
    site_header = "Admin Boutique"
    site_title = "Administration"
    index_title = "Tableau de bord"
    index_template = 'admin/index.html'

    # custom index view si besoin
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('', self.admin_view(self.my_index), name='index'),
        ]
        return custom_urls + urls

    def my_index(self, request):
        today = now()
        start_date = today - timedelta(days=30)  # 30 derniers jours

    # Nombre total d'utilisateurs
        total_users = User.objects.count()

    # Commandes totales
        total_orders = Order.objects.count()

    # Statistiques commandes par statut
        orders_status_qs = Order.objects.values('status').annotate(total=Count('id'))
        orders_status = {o['status']: o['total'] for o in orders_status_qs}
        orders_pending = orders_status.get('pending', 0)
        orders_managed = orders_status.get('managed', 0)

    # Promotions actives
        total_promotions = Promotion.objects.filter(active=True).count()

    # Revenus et commandes journaliers (30 derniers jours)
        daily_qs = (
           Order.objects.filter(created_at__gte=start_date, is_ordered=True, paid=True)
           .annotate(day=TruncDay('created_at'))
           .values('day')
           .annotate(
              total_revenue=Sum('total_price'),
              total_orders=Count('id')
           )
           .order_by('day')
        )

        chart_labels = [r['day'].strftime('%d %b') for r in daily_qs]
        chart_revenue = [float(r['total_revenue'] or 0) for r in daily_qs]
        chart_orders = [r['total_orders'] for r in daily_qs]

        # Clients les plus fidèles (top 3 par dépense totale)
        loyal_customers = (
            User.objects.annotate(
                total_spent=Sum('orders__total_price'),
                order_count=Count('orders')
            )
            .filter(total_spent__isnull=False)
            .order_by('-total_spent')[:3]
        )

        context = dict(
            self.each_context(request),
            total_products=Product.objects.count(),
            total_families=Family.objects.count(),
            total_orders=total_orders,
            total_recommendations=Recommendation.objects.filter(active=True).count(),
            total_promotions=total_promotions,
            total_users=total_users,
            top_products=Product.objects.annotate(purchase_count=Count('orderitem')).order_by('-purchase_count')[:5],
            recent_orders=Order.objects.filter(is_ordered=True).order_by('-id')[:3],
            orders_pending=orders_pending,
            orders_managed=orders_managed,
            chart_labels=chart_labels,
            chart_revenue=chart_revenue,
            chart_orders=chart_orders,
            loyal_customers=loyal_customers,
        )

        return TemplateResponse(request, self.index_template, context)



# ⚠️ Ceci est important pour l'import dans urls.py
admin_site = MyAdminSite(name='custom_admin')

# Enregistrer tes modèles
admin_site.register(Product)
admin_site.register(Family)
admin_site.register(Recommendation)
admin_site.register(Order)
admin_site.register(Promotion)

